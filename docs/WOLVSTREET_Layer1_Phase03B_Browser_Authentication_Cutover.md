# WOLVSTREET — Layer 1 Phase 03B: Browser Authentication Cutover

> Status: **IMPLEMENTED** — Architecture Council decisions D-40 to D-46 (LOCKED), implemented on `task/phase2-03b-auth-cutover`
> Scope: Internal — Layer 1 backend authentication protocol only
> Last Updated: 2026-10-02
> Source of Truth: Yes — the canonical record of Phase 03B (decisions D-40 to D-46, the protocol as implemented, its deployment prerequisites and acceptance criteria)
> Parent: [WOLVSTREET_Layer1_Authentication_Identity_Architecture.md](WOLVSTREET_Layer1_Authentication_Identity_Architecture.md) (D-01 to D-39; its §14 records D-40 to D-46 and points here)

**Related:** [identity-and-authentication.md](identity-and-authentication.md) (current implementation),
[authorization-boundaries.md](authorization-boundaries.md),
[database-provisioning.md](database-provisioning.md).

---

## 1. Purpose

Phase 03A built the server-side session infrastructure and left it inert
(D-39). Phase 03B is the **atomic cutover**: the Layer 1 browser now
authenticates only with a server-managed session referenced by a host-only
cookie on `app.wolvstreet.com`, and every earlier mechanism — the JWT bearer,
the OAuth2 password flow, browser CORS and legacy bcrypt credentials — is
removed in the same change. There is no dual mode.

## 2. Scope and non-goals

**In scope (D-43):** cookie sessions; `POST /auth/login`, `POST /auth/logout`,
`GET /auth/me`; the `current_session` dependency and renewal; authorization
from `ResolvedSession.roles`; the Origin and Fetch Metadata guard; login
throttling; Argon2id-only credentials; JWT and CORS removal; status
semantics; backend, integration, security and PostgreSQL tests; API/OpenAPI
documentation; the deployment and routing requirements of the protocol; and
the frontend *transport* change that same-origin `/api/v1` requires
(`frontend/src/api/client.js`, `frontend/vite.config.js`).

**Not in scope** (unchanged by 03B; each belongs to a later phase):

- password reset, password change (03C), transactional email, verification resend;
- public registration launch, session-management UI, sign-out-everywhere UI;
- CAPTCHA, risk engine, generic RBAC, generic membership framework;
- API v2, `api.wolvstreet.com`, non-browser authentication;
- every frontend authentication surface: login page, `AuthProvider`, auth
  state or context, protected routes, authenticated app shell, `/me`
  bootstrap, logout UX, and the Academy/Lab/Floor/Mind authenticated
  surfaces. A dedicated frontend phase follows once the backend is validated.

## 3. Relationship to Phase 03A and earlier decisions

Every decision D-01 to D-39 in the
[parent document](WOLVSTREET_Layer1_Authentication_Identity_Architecture.md)
stands. 03B relies on these in particular, without changing them:

| Decision | What 03B relies on |
|---|---|
| D-04, D-14 | Cookie sessions; same-origin `/api/*` on both hosts; relative `/api/v1`; no browser CORS |
| D-15, D-16 | 30-day rolling idle / 90-day absolute; ADMIN 12-hour idle / 90-day absolute |
| D-17 | Correct-password login of a pending identity → "verify your email"; generic failure otherwise |
| D-29 | Password change will revoke all sessions and issue one new session (03C); the 03B protocol keeps this possible: `create_session` + `revoke_all_sessions` on the anchor |
| D-35 | Any request resolving a valid session for an ACTIVE, verified identity is activity, even if it then gets 403 |
| D-36 | `UserAccount` row is the serialization anchor; authorization uses the immutable `ResolvedSession.roles` snapshot |
| D-37 | Renewal at most every 5 minutes by a conditional UPDATE; no token rotation; absolute lifetime never extended |
| D-38 | Cleanup is housekeeping, never a correctness dependency |
| D-39 | Argon2id before any lock; one short `FOR SHARE` transaction re-checks and creates the session; 03B is the activation boundary |

The 03A modules are activated as built: `app/services/auth_sessions.py`
(one function added: `revoke_session_by_token`) and
`app/core/session_cookie.py` (unchanged contract).

## 4. Decisions D-40 to D-46 (LOCKED)

| # | Decision | Implemented by |
|---|---|---|
| D-40 | **App-origin authentication boundary.** `app.wolvstreet.com` is the Layer 1 authentication authority: only it establishes, issues the cookie for, consumes, renews, revokes and clears sessions. Cookie `__Host-wolvstreet_session`: `Secure`, `HttpOnly`, `SameSite=Strict`, `Path=/`, no `Domain`. `www.wolvstreet.com` never establishes or consumes sessions. Both hosts may route `/api/*` for public-safe functionality; routing availability is not authentication authority. | `APP_ORIGIN`; `is_application_host` in login, logout and `current_session`; `session_cookie.py` |
| D-41 | **Login throttle transaction isolation.** Abuse-control counters are persisted in an independent short PostgreSQL transaction, committed before Argon2id and independently of the outcome; never under the `UserAccount` lock; keyed by trusted client IP + normalised identifier, as keyed digests; no permanent lockout; client IP only through configured trusted proxies. Thresholds and windows are configuration. | `app/services/login_throttle.py`, `app/core/client_ip.py`, `login_throttle` table |
| D-42 | **Legacy bcrypt retirement.** No production deployment and no real credentials exist, so bcrypt compatibility is removed entirely. Argon2id is the only password hashing scheme. No migration path. | `app/core/passwords.py`; `bcrypt` dependency removed |
| D-43 | **Backend-first cutover.** 03B is backend/protocol only (§2). | This document's scope |
| D-44 | **Origin + Fetch Metadata boundary.** For unsafe methods `Origin` must exist, equal `APP_ORIGIN` exactly, and not be `null`. `Sec-Fetch-Site`: `same-origin` allowed; `same-site` and `cross-site` refused for the app API; `none` only for safe navigation-style requests. Applies to unauthenticated state-changing endpoints too (login CSRF). JSON is not the defence; no synchronizer token in v1. Enforced before body validation. | `app/core/request_security.py` (`RequestOriginGuard`, pure ASGI) |
| D-45 | **Pending identity login.** Correct password + `PENDING_VERIFICATION` → `403 email_verification_required`, no session. Unknown, wrong password, suspended, deactivated → the generic failure. | `verify_login` (`app/services/identity.py`), login route |
| D-46 | **Public/application navigation separation.** `www` and `app` are freely navigable; navigation is not authentication; the boundary is authenticated API access. | The guard covers only the API prefix |

## 5. Host topology

```text
 www.wolvstreet.com  (public build)              app.wolvstreet.com  (authenticated build)
   │  free HTML navigation both ways (D-46)          │
   │  /api/* same-origin                             │  /api/* same-origin
   │  public reads only: no session cookie           │  sessions: login, /me, logout, protected API
   ▼                                                 ▼
              reverse proxy (Host preserved) ──► FastAPI /api/v1 ──► PostgreSQL
```

- The browser API base is the relative `/api/v1` on whichever host served the
  page. There is no `api.wolvstreet.com` and no CORS.
- The cookie is host-only (`__Host-`, no `Domain`), so browsers never send it
  to `www`. Independently, the backend accepts a session only when the request
  `Host` is APP_ORIGIN's host: a cookie that reached `www` (a misrouted proxy)
  is not consumed, and login/logout there are refused.
- On `www`, public `GET`s work (same-origin `Sec-Fetch-Site`); every
  state-changing request is refused because its `Origin` is not APP_ORIGIN.

## 6. Cookie and session architecture

```text
__Host-wolvstreet_session=<43-char token>; Max-Age=<seconds to absolute expiry>; Path=/; SameSite=Strict; Secure; HttpOnly
```

- Set **only** by `POST /auth/login`, after the session transaction commits;
  cleared **only** by `POST /auth/logout` (same attributes, `Max-Age=0`). A
  structural test pins both call sites.
- A 401 never clears it: an older request failing in one tab must not destroy
  a cookie a newer login set in another.
- Renewal never re-sends it and never rotates the token. Server-side
  `last_seen_at` carries the idle timeout; `Max-Age` tracks the absolute
  expiry.
- Tokens: 256-bit `secrets.token_urlsafe(32)`; only the SHA-256 digest is
  stored (03A).

**`current_session`** (`app/core/deps.py`), used by every protected route:

```text
request ─► RequestOriginGuard ─► Host == APP_ORIGIN host? ─no─► 401
        ─► cookie (APIKeyCookie, documented in OpenAPI)
        ─► resolve_session: session + identity + roles in ONE statement      ─invalid─► 401
        ─► renewal due (≥ 5 min)? conditional UPDATE + COMMIT (snapshot kept)
        ─► ResolvedSession ─► role dependency (uses ResolvedSession.roles) ─► handler
```

- Renewal commits before the handler runs, in its own short transaction, so
  D-35 holds even when authorization then answers 403.
- The renewal commit does **not** expire the loaded identity
  (`expire_on_commit` is suspended for that commit): the handler works on the
  identity exactly as resolved, and nothing lazily reloads a later state.
  `require_role`, `require_any_role` and `get_current_admin` read
  `ResolvedSession.roles`; `get_current_user` returns `ResolvedSession.user`
  for handlers and domain access checks.

## 7. Authentication flow

### 7.1 Login — `POST /api/v1/auth/login`

```text
RequestOriginGuard (D-44)                         403 request_origin_rejected
  → Host is APP_ORIGIN's host (D-40)               403 request_origin_rejected
  → body validation (email, password ≤ 1024)       422
  → TRANSACTION 1: count attempt (2 counters) ─► COMMIT        (D-41)
  → over a limit?                                  429 login_throttled + Retry-After
  → read identity, END the read transaction
  → Argon2id verification — no transaction, no lock (D-39)
      wrong password / unknown / unusable hash     401 (generic)
      PENDING_VERIFICATION + correct password      403 email_verification_required (D-45)
      SUSPENDED / DEACTIVATED + correct password   401 (generic)
  → TRANSACTION 2 (serialization anchor):
      stage Argon2id parameter upgrade, if any (conditional on the verified hash)
      SELECT useraccount … FOR SHARE; re-check ACTIVE, verified, credential unchanged
      INSERT auth_session ─► COMMIT
      changed since verification                   401 (generic), nothing created
  → Set-Cookie (only now)                          204 No Content
```

Every response under `/auth/` carries `Cache-Control: no-store`.

### 7.2 Logout — `POST /api/v1/auth/logout`

Idempotent. With a well-formed cookie, the named session is revoked
(`LOGOUT`) if it is not already revoked — whether valid or expired; an
already revoked session keeps its original time and reason. The cookie is
always cleared and the answer is always `204`, also without a cookie or with
an unknown or malformed one. It is still a state-changing request: the Origin
guard applies (no logout CSRF), and it is refused on a non-application host.

### 7.3 Current identity — `GET /api/v1/auth/me`

`200 {id, email, full_name, status, roles}` where `roles` is the
authorization snapshot (`ResolvedSession.roles`). Never a password hash,
session token, token digest or other secret. `401` without a valid session.

## 8. Login throttle transaction boundary

- **Independent transaction.** `record_login_attempt` atomically upserts the
  IP counter first, then conditionally upserts the identifier counter in the
  same short transaction (`INSERT … ON CONFLICT DO UPDATE … RETURNING`); the
  route
  commits at once, before reading the identity. Nothing later — a wrong
  password, a refused session, a failed session commit — can roll it back.
  The `UserAccount` row is never locked while counting.
- **Counters** (fixed windows; the IP counter is incremented for every
  attempt, while identifier counters are considered only while the IP is
  within its limit):

  | Counter | Default limit | Purpose |
  |---|---|---|
  | client IP | 100 / 15 min | spraying many accounts from one source |
  | client IP + normalised identifier | 10 / 15 min | guessing one account from one source |

  At most `LOGIN_THROTTLE_MAX_ATTEMPTS_PER_IP` distinct identifier rows can
  be admitted for one IP in one window, even under concurrent requests. Once
  the IP gate is over limit, later unique identifiers create no rows. The
  identifier counter can independently refuse attempts before the IP limit.
  There is deliberately no identifier-only counter, so nobody can lock a
  victim out from elsewhere; and no permanent lockout — a window ends. Over a
  limit is `429 login_throttled` with `Retry-After`, before any Argon2id.
- **Keys.** HMAC-SHA256 under `LOGIN_THROTTLE_SECRET` of a canonical key
  (`login`, scope, client subject, identifier); only the hex digest is stored.
  The identifier is the email normalised exactly as account lookup normalises
  it. The client subject is the IPv4 address or the IPv6 `/64`.
- **Client IP.** The socket peer, unless the peer is in `TRUSTED_PROXIES`;
  then `X-Forwarded-For` is walked from the right past trusted proxies and the
  first other address is the client. Forwarding headers from anyone else are
  ignored; a malformed entry stops the walk.
- **Ordering.** The IP upsert serializes same-subject requests before the
  optional identifier upsert. Distinct IPs never share identifier keys, and
  the atomic upserts cannot lose counts. A request that crosses the IP limit
  is refused before identifier state is allocated.
- **Cleanup.** `delete_stale_login_throttles` removes ended windows in bounded
  batches (`SKIP LOCKED`); housekeeping only, no scheduler yet.
- Settings: `LOGIN_THROTTLE_SECRET` (required),
  `LOGIN_THROTTLE_WINDOW_SECONDS`, `LOGIN_THROTTLE_MAX_ATTEMPTS_PER_IDENTIFIER`,
  `LOGIN_THROTTLE_MAX_ATTEMPTS_PER_IP`, `TRUSTED_PROXIES`.

## 9. Request-origin security model (D-44)

`RequestOriginGuard` is pure ASGI middleware ahead of routing, for every path
under the API prefix; refusals are `403 {"detail": {"code":
"request_origin_rejected", …}}` before the body is read.

| `Sec-Fetch-Site` | Safe methods (`GET`, `HEAD`, `OPTIONS`) | Unsafe methods |
|---|---|---|
| `same-origin` | allowed | `Origin` must equal APP_ORIGIN |
| `same-site` | **refused** | **refused** |
| `cross-site` | **refused** | **refused** |
| `none` | allowed (address bar, bookmark) | **refused** |
| absent | allowed | `Origin` must equal APP_ORIGIN |
| unknown value, or repeated | refused | refused |

For unsafe methods `Origin` must be present exactly once, not `null`, and
byte-for-byte equal to APP_ORIGIN (no trailing slash, case change, explicit
default port, other port, other scheme, subdomain or suffix). Absent Fetch
Metadata is accepted for safe methods so that non-browser monitors
(`/health`, `/ready`) and older browsers work; an unsafe request from such a
client still needs the exact Origin, and browsers send `Origin` on every
non-GET/HEAD request.

The layers together: exact Origin for writes; Fetch Metadata isolating the
API from sibling and foreign sites, including authenticated reads (which
renew, D-35); the host-only `SameSite=Strict` cookie; and the same-origin API.
Navigation outside the API prefix is not guarded (D-46).

## 10. Status semantics and API contract

| Status | Meaning | Body |
|---|---|---|
| 204 | Login succeeded (cookie set) / logout done | empty |
| 401 | No valid session (`/me`, protected routes) | `{"detail": "Authentication required."}` |
| 401 | Login: unknown, wrong password, suspended, deactivated, changed during sign-in | `{"detail": "Incorrect email or password"}` |
| 403 | Authenticated but lacks the role | `{"detail": "You do not have access to this resource."}` |
| 403 | Correct password, pending identity (D-45) | `{"detail": {"code": "email_verification_required", "message": …}}` |
| 403 | Origin / Fetch Metadata / non-application host | `{"detail": {"code": "request_origin_rejected", "message": …}}` |
| 404 | Domain resources that hide existence (unchanged) | domain error |
| 422 | Request shape | validation error |
| 429 | Login throttled | `{"detail": {"code": "login_throttled", …}}` + `Retry-After` |

*(Since Issue #94 (2026-10-09) every error body above that is a plain string is a
coded `{"detail": {"code", "message"}}` body, and validation errors no longer echo
input; the current contract is the *Browser error contract* in
[identity-and-authentication.md](identity-and-authentication.md).)*

No 401 carries `WWW-Authenticate` (there is no HTTP authentication scheme for
cookie sessions) and none clears the cookie. OpenAPI documents the cookie as
the `SessionCookie` API-key scheme and the login/logout responses above; the
`OAuth2PasswordBearer` scheme and `/auth/token` are gone.

## 11. Deployment prerequisites

Before the cutover is deployed anywhere:

1. **Same-origin routing.** Each host routes `/api/*` on its own origin to the
   backend; the frontend has no API URL (D-14). No CORS is configured anywhere.
2. **Host preserved.** The proxy passes the browser's original `Host` header
   (nginx `proxy_set_header Host $host`; Vite `changeOrigin: false`). The
   backend refuses to establish or accept sessions for any other host.
3. **`APP_ORIGIN=https://app.wolvstreet.com`** — required and validated in
   staging/production (HTTPS, exact serialised origin, not localhost).
4. **`LOGIN_THROTTLE_SECRET`** — required in every environment; in
   staging/production a random value of at least 32 bytes
   (`python -c "import secrets; print(secrets.token_urlsafe(32))"`).
   `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES` and
   `CORS_ORIGINS` are obsolete and ignored.
5. **Trusted proxies.** `TRUSTED_PROXIES` lists exactly the reverse proxies
   (IPs/CIDRs) in front of the backend; `0.0.0.0/0` and `::/0` are refused in
   staging/production. Run the ASGI server so that it does not itself trust
   forwarding headers from other senders (uvicorn: `--forwarded-allow-ips`
   limited to the proxy, or `--no-proxy-headers`).
6. **HTTPS** on both hosts (the `__Host-` cookie is `Secure`). Local
   development on `http://localhost` works because browsers treat localhost
   as a secure context.
7. **Migration** `d27a193d68ca` applied (§16).
8. **Clients.** No deployed client may depend on `/auth/token`, bearer tokens
   or CORS (none exists: §12).

## 12. JWT, CORS and bcrypt retirement

Consumers were searched before deletion: no frontend code, script or test
outside the backend's own JWT tests used bearer tokens (the frontend reset of
September 2026 removed the admin console), so the cutover is a hard removal.

| Removed | Where |
|---|---|
| JWT issuance/verification, `app/core/security.py`, `python-jose` | backend |
| `OAuth2PasswordBearer`, `/auth/token` (OAuth2 password form), `python-multipart` | backend |
| `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES` settings and validation | `config.py`, `.env.example`, CI |
| `CORSMiddleware`, `CORS_ORIGINS` and its production validation | `main.py`, `config.py`, `.env.example` |
| Absolute `VITE_API_BASE_URL` and its build-time requirement | frontend, CI |
| bcrypt verification, dummy bcrypt equalisation, `$2a$/$2b$/$2y$` handling, upgrade-on-login, `bcrypt` dependency, bcrypt tests | `passwords.py`, credentials service, tests |

Argon2id-only (D-42): a failed sign-in costs exactly one Argon2id computation
(real, or a dummy for an unknown account or an unusable stored value). A stored
bcrypt hash — even of the right password — is simply not a credential. Raising
the Argon2id parameters still upgrades a hash on its next successful sign-in;
that is a parameter upgrade, not legacy compatibility.

Application secrets still exist where needed (`LOGIN_THROTTLE_SECRET`);
removing the JWT signing secret does not mean there are none.

## 13. Frontend phase boundary

03B changes only frontend **transport**: `api/client.js` uses the relative
`/api/v1`, and the dev proxy keeps `Host`. Same-origin `fetch` sends the
cookie by default, so the next phase needs no transport work. Not built here:
login page, `AuthProvider`, auth state, protected routes, app shell, `/me`
bootstrap, logout UX, authenticated environment surfaces.

## 14. Accepted concurrency behaviour

Tested against PostgreSQL in `tests/test_postgres_auth_cutover.py` and
`tests/test_postgres_auth_sessions.py`:

- **Login vs suspension / deactivation / credential change.** Whichever
  commits first on the anchor wins: a change committed first makes the login
  re-read refuse (401, nothing created); a change starting during the login's
  `FOR SHARE` waits, then revokes the new session.
- **Login vs ADMIN grant.** A login waiting behind a grant creates its session
  after the grant, so the session carries the new privilege and is not
  revoked.
- **Request vs revocation.** A request that resolved its session before a
  revocation committed is ordered before it and completes; its renewal waits
  for the revocation's row lock, re-evaluates and writes nothing. The session
  stays revoked and the next request is 401. Accepted: authorization is
  decided at resolution, and nothing resurrects a session.
- **Throttle vs identity lock.** Counting attempts and Argon2id never wait for
  an identity lock; only session creation does.
- **Concurrent attempts.** Counts are never lost; exactly the limit gets
  through.
- **Concurrent logins** of one identity do not block each other (shared locks).

## 15. Implementation details chosen within the locked decisions

None of these changes a decision; each is an implementation detail (§12.2 of
the parent document) recorded for review:

1. **Host authority check** (D-40): the backend compares `Host` with
   APP_ORIGIN's host for login, logout and session resolution — defence in
   depth beyond the host-only cookie. Hence deployment prerequisite 2.
2. **Two throttle counters** (D-41): IP + identifier, and IP; IPv6 grouped by
   `/64`; fixed windows; defaults 10 and 100 per 15 minutes; successful
   attempts count; no reset on success.
3. **Fetch Metadata absent** is accepted (Origin still decides writes);
   `OPTIONS` is treated as safe; unknown or repeated values are refused.
4. **Login answers `204`** with no body; the frontend reads identity from
   `/auth/me`.
5. **Login password bound** of 1024 characters (422), so oversized input is
   refused before hashing.
6. **`no-store`** on everything under `/auth/`, on every response to a request
   carrying the session cookie, and on every response setting it.
7. **No `WWW-Authenticate`** on 401.
8. **Error codes**: `request_origin_rejected`, `email_verification_required`,
   `login_throttled`.

## 16. Migration

Revision **`d27a193d68ca`** (down: `643cc0a017ba`): additive `login_throttle`
table — `key_hash` (64 lowercase hex, PK, `ck_login_throttle_key_hash_hmac_hex`),
`window_started_at`, `attempts` (`ck_login_throttle_attempts_positive`), index
on `window_started_at`. No enum, trigger or function; no existing row changes.
Downgrade drops it (every window restarts). No data migration: there are no
JWTs to revoke (stateless, unused) and no bcrypt hashes to convert (D-42).

## 17. Tests and acceptance criteria

| Area | Tests |
|---|---|
| Cookie (name, `__Host-`, Secure, HttpOnly, SameSite=Strict, Path=/, no Domain, Max-Age, only login sets / only logout clears) | `test_auth.py` |
| Login (valid, invalid, unknown, pending, suspended, deactivated, malformed; no session or cookie unless committed; identity changed mid-login; `no-store`) | `test_auth.py`, `test_credentials.py` |
| Logout (valid, expired, revoked, missing, malformed, idempotent, clearing) | `test_auth.py` |
| `/me` (valid; missing, malformed, unknown, bearer-only, revoked, expired, idle, suspended, deactivated cookie; no secrets; not consumed on another host) | `test_auth.py` |
| Renewal (5-minute boundary, rolling idle, absolute, ADMIN 12 h, D-35 on 403, invalid never renews, snapshot kept after commit) | `test_auth.py` |
| Authorization (snapshot roles, role changes, ADMIN changes force fresh login) | `test_auth.py`, `test_identity_auth.py`, `test_authorization_boundaries.py` |
| Origin / Fetch Metadata matrix (24 cases × 7 methods; login CSRF; authenticated writes and reads; before body parsing; D-46) | `test_request_security.py` |
| Throttling (before Argon2id, committed before verification, never rolled back, 429, dimensions, normalisation, window end, digests, trusted proxies) | `test_login_throttle.py` |
| No JWT / CORS / bcrypt path, obsolete dependencies removed | `test_request_security.py`, `test_credentials.py` |
| Configuration validation | `test_production_readiness.py` |
| PostgreSQL races (§14), throttle atomicity and independence | `test_postgres_auth_cutover.py` |
| Migration schema, invariants, downgrade, additivity | `test_postgres_migrations.py` |

Acceptance: the whole backend suite passes on SQLite and PostgreSQL; the
frontend tests, lint and build pass with no API URL configured.

## 18. Deferred work

**Phase 03C** (protocol already prepared): password change per D-29 —
verify the current password with no lock, then on the anchor revoke all
sessions (`PASSWORD_CHANGE`) and create one new session, issuing its cookie
after commit; password reset per D-10.

**Later:** frontend authentication phase (§13); transactional email and
verification resend; sign-out-everywhere and session-management UI; a
scheduler for `delete_stale_sessions` and `delete_stale_login_throttles`;
throttling of registration, verification resend and reset (§11.1 item 8 of
the parent — 03B throttles login only); security response headers
(`Referrer-Policy`, CSP); structured security logging.

## 19. Conflict register and Council notes

Resolved by 03B (parent document §13.2): **C-04** (bcrypt — removed, D-42),
**C-13** (bearer JWT), **C-14** (CORS), **C-15** (absolute API URL),
**C-18** (tests encoding JWT/CORS/bcrypt).

No conflict with D-01 to D-46 was found. For Council awareness, not as
conflicts:

- Parent §11.2 (non-binding guidance) suggested "require a JSON content type";
  D-44 states JSON is not the defence, and 03B does not rely on it.
- Parent §11.1 item 8 asks for throttling of registration, resend and reset
  too; 03B implements login throttling (D-41) only, and the rest remains with
  those flows' phases.

## 20. Revision log

| Revision | Date | Change |
|---|---|---|
| 1 | 2026-10-02 | Phase 03B implemented: D-40 to D-46 recorded; protocol, deployment prerequisites, tests and accepted concurrency behaviour documented |
