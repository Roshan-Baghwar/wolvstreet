"""The Layer 1 session cookie contract (architecture §7.4, §11.1, D-40).

Issued only by login and by password change (which replaces every session
with one new one, D-29, Phase 03C) and cleared only by logout and by a
completed password reset (which revokes every session and creates none,
D-10), all on the application host ``app.wolvstreet.com`` (Phase 03B). A 401 never clears it: an older
request failing must not destroy a cookie a newer login just set in another
tab.

    __Host-wolvstreet_session=<token>; Secure; HttpOnly; SameSite=Strict; Path=/

No ``Domain`` attribute (the ``__Host-`` prefix forbids one), so the cookie
belongs to the exact host that set it and is never shared with
``www.wolvstreet.com`` or any other sibling. The cookie is set once, at
session creation, to expire with the session's absolute lifetime; renewal
never refreshes it (server-side ``last_seen_at`` carries the idle timeout).
"""
from datetime import datetime
from typing import Optional

from starlette.responses import Response

from app.core.time import utc_now_naive


SESSION_COOKIE_NAME = "__Host-wolvstreet_session"
_ATTRIBUTES = {"path": "/", "domain": None, "secure": True, "httponly": True, "samesite": "strict"}


def set_session_cookie(response: Response, token: str, *, absolute_expires_at: datetime,
                       now: Optional[datetime] = None) -> None:
    """Hand a newly created session's token to the browser. The only place a
    raw session token leaves the server."""
    remaining = absolute_expires_at - (now or utc_now_naive())
    response.set_cookie(SESSION_COOKIE_NAME, token, max_age=max(int(remaining.total_seconds()), 0), **_ATTRIBUTES)


def clear_session_cookie(response: Response) -> None:
    """Tell the browser to drop the session cookie (same attributes, expired)."""
    response.delete_cookie(SESSION_COOKIE_NAME, **_ATTRIBUTES)
