# Authorization Boundaries

Technical note for Phase 2 Task 04. Product intent lives in
[WOLVSTREET_Product_Architecture_v2.md](WOLVSTREET_Product_Architecture_v2.md).
Identity and sign-in are described in
[identity-and-authentication.md](identity-and-authentication.md), and the
identity ↔ Academy participant link in
[identity-product-participant-boundary.md](identity-product-participant-boundary.md).

## Rule

```text
UserAccount       ≠ membership
UserRole          ≠ product membership
Student.user_id   ≠ Academy entitlement
Academy participation ≠ Lab membership
authentication    ≠ product access
```

## Layering

Every protected request passes through the same pipeline. Each layer is a
FastAPI dependency; a later layer depends on the earlier ones and never
repeats their checks.

```text
request
  │
  ▼  1. Authentication            app/core/deps.py · get_current_user
  │     valid bearer token, known identity, status == ACTIVE          else 401
  ▼  2. Platform role             app/core/deps.py · require_role / require_any_role / get_current_admin
  │     holds the role(s) the endpoint lists                          else 403
  ▼  3. Domain participation      owned by the domain, e.g. app/core/academy_access.py
  │     the identity is linked to this domain's participant record    else 403
  ▼  4. Resource / domain rules   the endpoint or domain service
        this record is the caller's; enrollment/billing/consent state  404 / 409 / 403
```

An endpoint uses layer 2, layer 3, or both, depending on the resource:

| Resource | Required |
|---|---|
| Platform administration (all current admin console routes) | `get_current_admin` |
| Future staff operation | `require_any_role(STAFF, ADMIN)` (or whichever roles the endpoint explicitly accepts) |
| Future mentor action | `require_role(MENTOR)` plus any domain check (e.g. mentor of *this* cohort) |
| Academy participant resource | `require_academy_participant` + `ensure_own_student` + any lifecycle check |
| Future Lab member resource | a Lab-owned dependency on a Lab-owned member record (not built) |
| Floor / Mind | their own dependencies when those domains exist (not built) |

## Layer 1 — Authentication

`get_current_user` (alias `require_authenticated_user`) decodes the JWT
(`sub`, `exp`, both required), loads the `UserAccount` and requires
`status == ACTIVE`. Missing, malformed, expired or unknown-subject tokens and
DISABLED accounts all return the same `401 Invalid or expired credentials`
with `WWW-Authenticate: Bearer`. Status and roles are re-read from the
database on every request, so disabling an account or revoking a role takes
effect immediately. Route handlers must not re-check status: every other
authorisation dependency is built on `get_current_user`.

Authentication alone grants only `GET /auth/me`.

## Layer 2 — Platform roles

| Role | Semantics | Used by today |
|---|---|---|
| `ADMIN` | Platform-wide administrative authority. | Every admin console route (114 routes, via `get_current_admin`). |
| `STAFF` | Operational authority, only where an endpoint explicitly accepts it. | No route yet. |
| `MENTOR` | Mentoring/instructor capability, only where an endpoint explicitly requires it. | No route yet. |
| `MEMBER` | An ordinary authenticated platform identity. Grants access to **no** product. | No route yet. |

- Roles are **not hierarchical**. ADMIN does not imply STAFF, MENTOR or
  MEMBER, and no role implies ADMIN. An endpoint lists every role it accepts.
- An identity may hold several roles, or none.
- Roles are platform-level. Product participation or product capability
  (`ACADEMY_STUDENT`, `LAB_MEMBER`, `FLOOR_TRADER`, `INSTRUCTOR`, `COUNSELOR`, …)
  is **not** a role. It belongs in the domain that owns that product.

Primitives:

| Dependency | Meaning | Failure |
|---|---|---|
| `require_role(role)` | holds `role` | 401 / 403 |
| `require_any_role(*roles)` | holds at least one of `roles` (empty set rejected at import time) | 401 / 403 |
| `get_current_admin` | holds ADMIN. This is a named dependency so route inventories and tests can find every admin route. | 401 / 403 |

403 responses use one generic message and do not name the missing role.

## Layer 3 — Domain participation (Academy)

`app/core/academy_access.py` is the Academy side of the boundary:

- `require_academy_participant` → the caller's own legacy `Student` record,
  resolved by `student.user_id == current_user.id`. Returns **403** when no
  record is linked. It ignores platform roles, so an ADMIN with no link is not
  a participant. It also ignores email: a `Student` with the same email but
  no link does not count.
- `ensure_own_student(participant, student_id)` → **404** unless the path's
  `student_id` is the caller's own record. Another participant's record looks
  exactly like one that does not exist, so its existence is not disclosed.

```python
@router.get("/academy/students/{student_id}/attendance")
def my_attendance(student_id: UUID, participant: Student = Depends(require_academy_participant), ...):
    ensure_own_student(participant, student_id)
    ...  # then any lifecycle rule (active enrollment, etc.)
```

Participant-facing endpoints should prefer "me"-shaped routes that take no
`student_id` at all. If a route does take an id, it must call
`ensure_own_student`.

**What the link means.** `UserAccount` + `student.user_id` means *this identity
is this Academy participant record*. It does **not** mean an active
enrollment, an event registration, access to every Academy resource, Lab
membership, Floor access, or any other entitlement. Endpoints that need those
states must check them in layer 4. This dependency does not do it for them.

**Other domains.** Lab, Floor and Mind will each add their own module of this
kind (for example `lab_access.py` over a Lab-owned member record keyed by
`user_id`) when they are built. There is deliberately **no**
`require_product_membership` and no `ProductMembership` table, because the
products have different lifecycles and eligibility rules. Academy access never
implies Lab access. The legacy Lab eligibility rule (an active Academy
enrollment or graduation, see [wolvs-lab-foundation.md](wolvs-lab-foundation.md))
is an admin-side policy and is not an authorisation grant.

## Dependency direction

```text
app/core/security.py ─┐
app/models/identity.py├─► app/core/deps.py ◄── app/core/academy_access.py ──► app/services/academy_participants.py
app/services/identity.py┘        ▲
                                 └── admin routes (get_current_admin)
```

The identity layer (`deps.py`, `security.py`, `services/identity.py`,
`models/identity.py`, `routes/auth.py`) imports no product module. Domain
access modules import `deps.py`, never the other way round. Tests
(`test_identity_and_platform_authorisation_do_not_import_domain_modules`,
`test_identity_layer_does_not_reference_product_participation`) enforce this.

## Route audit (Task 04)

All 124 mounted routes were enumerated from the application:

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
  route returns 403 to a MEMBER+STAFF+MENTOR identity.

Known limitations / follow-up (not changed in Task 04):

- Everything operational requires ADMIN. When STAFF is meant to run parts of
  the admin console, the relevant routes must be moved deliberately to
  `require_any_role(STAFF, ADMIN)`, route by route.
- Public `POST /leads` and `POST /waitlist` have no rate limiting or abuse
  protection. `GET /waitlist/count` exposes the size of an in-memory list.
- Tokens cannot be revoked individually (logout is client-side). Disabling
  the account is the revocation mechanism.
- Audit columns keep historical names (`created_by_admin_id`, …).
