"""The browser request-security boundary of the Layer 1 API (architecture
D-40, D-44).

``RequestOriginGuard`` is pure ASGI middleware in front of routing, so a
refused request is answered before its body is read, parsed or validated. It
applies to every path under the API prefix, authenticated or not -- login
included (login CSRF):

    Sec-Fetch-Site    same-origin              allowed
                      same-site, cross-site    refused, every method
                      none                     allowed for safe methods only
                                               (user-initiated navigation)
                      absent                   allowed (non-browser client or
                                               older browser); Origin still
                                               decides unsafe methods
                      anything else, repeated  refused

    unsafe methods    exactly one Origin header, equal to APP_ORIGIN;
    (POST, PUT,       absent, "null" or any other value is refused
     PATCH, DELETE…)

Safe methods are guarded too: an authenticated GET renews session activity
(D-35), so a sibling host's request is not harmless. Together with the
host-only ``SameSite=Strict`` cookie and the same-origin ``/api/v1``, this is
the whole CSRF defence: no synchronizer token (D-44). JSON is the API's
content type, not a defence.

The guard also marks authentication traffic non-cacheable: responses under
``/auth/``, responses to requests carrying the session cookie and responses
that set or clear it get ``Cache-Control: no-store``.

Paths outside the API prefix are not guarded: navigation between
``www.wolvstreet.com`` and ``app.wolvstreet.com`` is free (D-46).
"""
from typing import Optional

from starlette.datastructures import Headers, MutableHeaders
from starlette.requests import Request, cookie_parser
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.session_cookie import SESSION_COOKIE_NAME


SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
_FETCH_SITE_VALUES = frozenset({"same-origin", "same-site", "cross-site", "none"})

REQUEST_ORIGIN_REJECTED = {
    "code": "request_origin_rejected",
    "message": "This request must come from the WOLVSTREET application.",
}


def request_refusal(method: str, origins: list[str], fetch_sites: list[str], app_origin: str) -> Optional[str]:
    """Why this request must be refused, or None. Pure: ``origins`` and
    ``fetch_sites`` are every value of the ``Origin`` and ``Sec-Fetch-Site``
    headers; ``app_origin`` is the configured APP_ORIGIN."""
    if len(fetch_sites) > 1:
        return "repeated Sec-Fetch-Site"
    fetch_site = fetch_sites[0] if fetch_sites else None
    if fetch_site is not None and fetch_site not in _FETCH_SITE_VALUES:
        return "unknown Sec-Fetch-Site"
    if fetch_site in {"same-site", "cross-site"}:
        return f"Sec-Fetch-Site {fetch_site}"
    if method in SAFE_METHODS:
        return None
    if fetch_site == "none":
        return "Sec-Fetch-Site none on an unsafe method"
    if len(origins) != 1:
        return "missing or repeated Origin"
    if origins[0] != app_origin:  # also refuses the opaque origin "null"
        return "foreign Origin"
    return None


def is_application_host(request: Request, app_host: str) -> bool:
    """Whether the request was addressed to the authentication authority
    (D-40): its ``Host`` is APP_ORIGIN's ``host[:port]``. Only that host
    establishes, consumes, renews, revokes or clears sessions; the proxy must
    pass the original ``Host`` through."""
    return request.headers.get("host", "").lower() == app_host


class RequestOriginGuard:
    def __init__(self, app: ASGIApp, *, app_origin: str, api_prefix: str) -> None:
        self.app = app
        self.app_origin = app_origin
        self.api_prefix = api_prefix.rstrip("/")
        self.auth_prefix = f"{self.api_prefix}/auth/"

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        path = scope.get("path", "") if scope["type"] == "http" else ""
        if not (path == self.api_prefix or path.startswith(self.api_prefix + "/")):
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        if request_refusal(scope["method"], headers.getlist("origin"), headers.getlist("sec-fetch-site"),
                           self.app_origin) is not None:
            response = JSONResponse({"detail": REQUEST_ORIGIN_REJECTED}, status_code=403,
                                    headers={"Cache-Control": "no-store"})
            await response(scope, receive, send)
            return

        no_store = path.startswith(self.auth_prefix) or SESSION_COOKIE_NAME in cookie_parser(headers.get("cookie", ""))

        async def send_no_store(message: Message) -> None:
            if message["type"] == "http.response.start":
                response_headers = MutableHeaders(scope=message)
                if no_store or any(value.startswith(SESSION_COOKIE_NAME + "=")
                                   for value in response_headers.getlist("set-cookie")):
                    response_headers["Cache-Control"] = "no-store"
            await send(message)

        await self.app(scope, receive, send_no_store)
