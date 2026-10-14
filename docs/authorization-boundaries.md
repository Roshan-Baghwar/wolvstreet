# Authorization Boundaries

Technical note for Phase 2 Task 04. Product intent lives in
[WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md](WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md).
Identity and sign-in are described in
[identity-and-authentication.md](identity-and-authentication.md), and the
identity ↔ product participant rule in
[identity-product-participant-boundary.md](identity-product-participant-boundary.md).

> **Phase 2 Task 10 (clean-slate reset).** The legacy Academy access module
> (`app/core/academy_access.py`, built on the retired `Student` record) and
> every legacy admin route were removed. Layers 1–2 below are unchanged; layer 3
> is currently empty and is rebuilt by each V2 domain. The Task 04 route audit
> is kept below as history, followed by the current inventory.

## Rule

```text
UserAccount       ≠ membership
UserRole          ≠ product membership
Academy participation ≠ Lab membership
authentication    ≠ product access
```

Authentication is system-wide (one `UserAccount`, one sign-in for every
product); participation and access are decided per domain. There are no
product-specific accounts or login systems.

## Layering

Every protected request passes through the same pipeline. Each layer is a
FastAPI dependency; a later layer depends on the earlier ones and never
repeats their checks.

```text
request
  │
  ▼  0. Request origin            app/core/request_security.py · RequestOriginGuard (ASGI, before routing)
  │     Origin / Fetch Metadata of the application origin (D-44)        else 403
  ▼  1. Authentication            app/core/deps.py · current_session / get_current_user
  │     valid session cookie, ACTIVE, email verified                  else 401
  ▼  2. Platform role             app/core/deps.py · require_role / require_any_role / get_current_admin
  │     holds the role(s) the endpoint lists                          else 403
  ▼  3. Domain participation      owned by each V2 domain's access module (none built yet)
  │     the identity is linked to this domain's participant record    else 403
  ▼  4. Resource / domain rules   the endpoint or domain service
        this record is the caller's; domain lifecycle state            404 / 409 / 403
```

An endpoint uses layer 2, layer 3, or both, depending on the resource:

| Resource | Required |
|---|---|
| Platform administration (future admin routes) | `get_current_admin` |
| Future staff operation | `require_any_role(STAFF, ADMIN)` (or whichever roles the endpoint explicitly accepts) |
| Future mentor action | `require_role(MENTOR)` plus any domain check (e.g. mentor of *this* cohort) |
| Future Academy participant resource | an Academy-owned dependency on the V2 Academy participant record (not built) |
| Future Lab member resource | a Lab-owned dependency on a Lab-owned member record (not built) |
| Floor / Mind | their own dependencies when those domains exist (not built) |

## Layer 1 — Authentication

`current_session` reads the `__Host-wolvstreet_session` cookie (only on the
application host, D-40) and resolves it with `resolve_session`: the session
must be unrevoked and within its absolute and idle lifetimes, and its identity
ACTIVE with a verified email address, all read from the database in one
statement. Missing, malformed, unknown, revoked or expired sessions and
inactive or unverified identities all return the same
`401 authentication_required` body (Issue #94); a 401 never clears the cookie. A resolved
session is authenticated activity (D-35) and is renewed at most every five
minutes before the handler runs. `get_current_user` (alias
`require_authenticated_user`) returns its identity. The role dependencies
authorise with `ResolvedSession.roles` -- the roles read in that same
statement (D-36) -- never with a later reload of `UserAccount.roles`. Route
handlers must not re-check status: every other authorisation dependency is
built on `current_session`. There is no bearer or JWT authentication
(Phase 03B, [cutover record](WOLVSTREET_Layer1_Phase03B_Browser_Authentication_Cutover.md)).

Authentication alone grants only `GET /auth/me`.

## Layer 2 — Platform roles

| Role | Semantics | Used by today |
|---|---|---|
| `ADMIN` | Platform-wide administrative authority. | No route yet (the legacy admin routes were retired in Task 10); every future admin route uses `get_current_admin`. |
| `STAFF` | Operational authority, only where an endpoint explicitly accepts it. | No route yet. |
| `MENTOR` | Mentoring/instructor capability, only where an endpoint explicitly requires it. | No route yet. |

- Roles are **not hierarchical**. ADMIN does not imply STAFF or MENTOR, and
  no role implies ADMIN. An endpoint lists every role it accepts.
- An identity may hold several roles, or none. An ordinary participant holds
  none: the generic `MEMBER` role is retired (Layer 1 architecture D-19,
  revision `38eeed05f0b0`).
- Roles are platform-level. Product participation or product capability
  (`ACADEMY_STUDENT`, `LAB_MEMBER`, `FLOOR_TRADER`, `INSTRUCTOR`, `COUNSELOR`, …)
  is **not** a role. It belongs in the domain that owns that product.

Primitives:

| Dependency | Meaning | Failure |
|---|---|---|
| `require_role(role)` | holds `role` | 401 / 403 |
| `require_any_role(*roles)` | holds at least one of `roles` (empty set rejected at import time) | 401 / 403 |
| `get_current_admin` | holds ADMIN. This is a named dependency so route inventories and tests can find every admin route. | 401 / 403 |

403 responses are one generic `403 forbidden` body (Issue #94) and do not name the missing role.

## Layer 3 — Domain participation

Each product domain owns its own access module, layered after layers 1–2 and
resolving the caller's participant record in that domain by
`<domain participant>.user_id == current_user.id`:

- a missing record is **403**, whatever platform roles the caller holds (an
  ADMIN with no participant record is not a participant) and regardless of any
  matching email;
- a path id that names someone else's record is **404**, indistinguishable
  from a record that does not exist.

Participant-facing endpoints should prefer "me"-shaped routes that take no
record id at all.

**Current state.** The legacy Academy module (`require_academy_participant` /
`ensure_own_student` over `student.user_id`) was retired with `Student` in
Task 10. The V2 Academy access module, `app/core/academy_access.py` (Phase 3
Task 05), resolves the caller's `AcademyParticipant` by `user_id`. Because the
first registration creates that record (Academy spec §19), its "me" routes
return empty lists rather than 403 before then, and a record addressed by id
that is not the caller's is 404. V2 Lab (Lab spec §9, §24) adds its own module
when built.

**What a participant link means.** It means *this identity is this domain's
participant record*. It does **not** mean an event registration, an active
membership, access to every resource of the product, or any entitlement in
another product. Endpoints that need those states check them in layer 4.

**No generic membership.** There is deliberately **no**
`require_product_membership` and no `ProductMembership` table, because the
products have different lifecycles and rules. Academy participation never
implies, gates or feeds Lab access; the Lab never reads Academy data
(`test_lab_modules_never_import_academy_modules` guards the import direction).

## Dependency direction

```text
app/core/security.py ─┐
app/models/identity.py├─► app/core/deps.py ◄── future domain access modules (Academy, Lab, …)
app/services/identity.py┘        ▲
                                 └── future admin routes (get_current_admin)
```

The identity layer (`deps.py`, `security.py`, `services/identity.py`,
`models/identity.py`, `routes/auth.py`) imports only identity-layer modules and
never a product module. Domain access modules import `deps.py`, never the other
way round. Tests
(`test_identity_and_platform_authorisation_depend_only_on_the_identity_layer`,
`test_identity_layer_does_not_reference_product_participation`) enforce this.

## Route audit (Task 04, historical)

> Historical snapshot of the retired legacy backend. The admin-console and
> public legacy routes below were removed in the Task 10 clean-slate reset and
> are not part of the v2 backend.

All 124 mounted routes were enumerated from the application at the time:

| Class | Count | Guard |
|---|---|---|
| Admin console / operations (students, cohorts, enrollments, consents, payments, billing, finance, Lab memberships, evaluations, legacy archive, …) | 114 | `get_current_admin` |
| Identity | 1 | `GET /auth/me`: `get_current_user` |
| Public | 9 | `/`, `/health`, `/ready`, `POST /auth/login`, `POST /auth/token`, `POST /waitlist`, `GET /waitlist/count`, `POST /leads` (landing-page form), `POST /webhooks/razorpay` (Razorpay HMAC signature) |

Findings:

- Authorisation is centralised: there are no ad-hoc `if current_user:`
  checks and no role or status checks outside `app/core/deps.py`.
- No route authorises on authentication alone except `/auth/me`, which returns
  only the caller's own identity.
- There are no participant-facing routes yet. Every route that takes a
  `student_id`, `enrollment_id`, etc. is admin-only, so there is currently no
  path by which one ordinary user can read another user's resources.
- `test_route_inventory_every_non_public_route_keeps_its_admin_guard` pins
  the public/identity route set and the admin route count, and
  `test_every_admin_route_rejects_an_authenticated_member` checks each admin
  route returns 403 to a STAFF+MENTOR identity.

## Current route inventory (Task 10)

After the clean-slate reset the application mounts only the foundation:

| Class | Routes | Guard |
|---|---|---|
| Admin | `/academy/admin/…` (Phase 3 Task 05) | `get_current_admin` |
| Admin | `/admin/identities/…` (G-3A, Issue #140): exact-address lookup, read, suspend, restore. **ADMIN-only**; STAFF and MENTOR get 403. The suspend and restore actions also re-check the acting identity's ACTIVE status, ADMIN role and request session inside the action's transaction | `get_current_admin` |
| Identity | `GET /auth/me`, `POST /auth/change-password` (`current_session`); `/academy/me/…` (Phase 3 Task 05, `get_current_user`) | session cookie |
| Public | `/`, `/health`, `/ready`, `POST /auth/login`, `POST /auth/logout`, `GET /auth/registration-terms` (Issue #94), `POST /auth/register`, `POST /auth/verify-email`, `POST /auth/resend-verification`, `POST /auth/password-reset/request`, `POST /auth/password-reset/complete` (G-2A, Issue #136); `GET /academy/events…` (Phase 3 Task 05), `GET /academy/participation-policy` (OQ-4, Academy spec §9.9.4) | none (state-changing requests still need the application origin, D-44) |

Structural tests replace the Task 04 counts (Clean-Slate D11):

- `test_route_inventory_every_non_public_route_keeps_its_admin_guard` requires
  every route outside an explicit public/identity allowlist to depend on
  `get_current_admin`. Adding a public route is a deliberate, reviewed change
  to that allowlist.
- `test_every_admin_route_rejects_an_authenticated_member` checks every admin
  route (as V2 domains add them) returns 403 to a STAFF+MENTOR identity.
- `test_every_mounted_route_comes_from_the_audited_route_modules` ensures
  nothing is mounted around the audited route modules.

Known limitations / follow-up:

- When STAFF is meant to run operations, routes must accept
  `require_any_role(STAFF, ADMIN)` deliberately, route by route.
- Tokens cannot be revoked individually (logout is client-side). Disabling
  the account is the revocation mechanism.
- Any future public write route (e.g. a V2 enquiry capture) needs rate
  limiting / abuse protection designed with it.
