"""The Layer 1 session cookie contract (architecture §7.4, §11.1).

Phase 03A: defined and tested, **not used**. No route sets or reads this
cookie yet; Phase 03B activates it on ``app.wolvstreet.com``.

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
