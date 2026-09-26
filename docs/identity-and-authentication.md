# Identity and Authentication

Technical note for Phase 2 Task 02. Product intent lives in
[WOLVSTREET_Product_Architecture_v2.md](WOLVSTREET_Product_Architecture_v2.md);
this document only describes how identity is implemented.

## Rule

**Identity is not product membership.** A `UserAccount` says who someone is
and how they sign in. Being an Academy participant, Lab member, Floor
participant or Mind client is owned by each product's domain and must not be
added to the identity table or to the auth primitives.

How a product domain attaches its own participant record to an identity
(`student.user_id` for the legacy Academy `Student`) is described in
[identity-product-participant-boundary.md](identity-product-participant-boundary.md).
`student_id` is a legacy Academy-domain identifier, not an identity id.

## Model

| Table | Purpose | Columns |
|---|---|---|
| `useraccount` (`UserAccount`) | The single WOLVSTREET identity | `id` UUID PK, `email` (unique, stored lower-case, `ck_useraccount_email_lowercase`), `hashed_password` (bcrypt), `full_name`, `status` (`accountstatus`: ACTIVE, DISABLED), `created_at`, `updated_at` |
| `userrole` (`UserRole`) | Authorisation roles held by a user | PK (`user_id` → `useraccount.id`, `role` `identityrole`: MEMBER, STAFF, MENTOR, ADMIN), `created_at` |

### Status

`status` is NOT NULL with no database default, so a row can only be created
with an explicit status (the ORM default is ACTIVE). Only ACTIVE may
authenticate: `UserAccount.is_active` is `status == ACTIVE`, so any other value
— including one added later — is treated as inactive. DISABLED accounts are
kept for audit history; their existing tokens stop working immediately.

### Roles

| Role | Meaning |
|---|---|
| MEMBER | Authenticated ordinary platform identity. Says nothing about Academy, Lab, Floor or Mind participation; no route currently requires it. |
| STAFF | Operational authority where an endpoint explicitly accepts it. No route uses it yet. |
| MENTOR | Mentoring/instructor capability where an endpoint explicitly requires it. No route uses it yet. |
| ADMIN | Platform-wide administrative authority (every current admin route). |

Full semantics and the authorisation layering are in
[authorization-boundaries.md](authorization-boundaries.md).

An identity may hold **no roles**; that is valid and grants nothing beyond
`/auth/me`. Roles are never implied: `create_user` grants exactly the roles it
is given, and ADMIN is granted only by `create_admin` or an explicit call.
When ordinary participants are onboarded in future, the onboarding flow should
call `create_user(..., roles=[IdentityRole.MEMBER])`; product enrolment is then
recorded separately in the product's own domain.

A user may hold several roles (e.g. STAFF and MENTOR). Roles are **not
hierarchical**: ADMIN does not imply STAFF or MENTOR. An endpoint lists every
role it accepts. Existing audit columns keep their historical names
(`created_by_admin_id`, `actor_admin_id`, …) and now reference `useraccount.id`.

### Email

Emails are the login identifier, stored lower-case (DB CHECK). New identities
created through `create_user` / `create_admin` must pass `EmailStr` validation,
which also rejects reserved domains such as `.invalid`. Stored rows are **not**
re-validated on output: `/auth/me` returns `email` as a plain string so that
historical rows written directly by verifier scripts (e.g.
`…@example.invalid`, password hash `x`) cannot turn identity resolution into a
500. JSON login keeps `EmailStr` input validation; such rows should be
disabled operationally.

There is no public registration. Accounts are provisioned by
`python -m app.scripts.create_admin` (ADMIN) or `app/services/identity.py`
(`create_user`, `grant_role`, `revoke_role`).

## Authentication

```
POST /api/v1/auth/login  {email, password}   ─┐
POST /api/v1/auth/token  (OAuth2 form)        ├─► JWT (HS256, sub=user id, exp) ─► Authorization: Bearer
GET  /api/v1/auth/me     → {id, email, full_name, status, roles}
```

- Any **active** identity can sign in; login does not look at roles.
- Unknown email, wrong password and disabled account all return the same
  `401 Incorrect email or password`; unknown emails still run a bcrypt verify.
- Emails are matched case-insensitively (normalised to lower case).
- The token carries only `sub` and `exp`. Status and roles are read from the
  database on every request, so disabling an account or revoking a role takes
  effect immediately.
- Logout is client-side (discard the token); tokens expire after
  `ACCESS_TOKEN_EXPIRE_MINUTES`.

## Authorisation primitives (`app/core/deps.py`)

| Dependency | Meaning | Failure |
|---|---|---|
| `get_current_user` / `require_authenticated_user` | Valid token, active identity | 401 |
| `require_role(role)` | Authenticated and holds `role` | 401 / 403 |
| `require_any_role(*roles)` | Authenticated and holds at least one of `roles` | 401 / 403 |
| `get_current_admin` | Authenticated and holds ADMIN (used by every admin route) | 401 / 403 |

```python
@router.get("/mentoring")
def view(user: UserAccount = Depends(require_any_role(IdentityRole.MENTOR, IdentityRole.ADMIN))): ...
```

Product checks ("is this user a Lab member?") belong in the product's own
access module, layered after these dependencies (Academy:
`app/core/academy_access.py`). Do not add `require_lab_user`-style
primitives to `deps.py`. See [authorization-boundaries.md](authorization-boundaries.md).

The admin console (`frontend/src/auth/adminSession.js`) only keeps a session
whose `/auth/me` profile is active and includes `admin`.

## Migration `a3f1c9e7b2d4` (from `9c4e7a1b3d62`)

1. Refuse if any emails collide case-insensitively.
2. Rename `adminuser` → `useraccount` in place (ids and all audit FKs preserved;
   index and primary key renamed).
3. `is_active` → `status` (true → ACTIVE, false → DISABLED); `updated_at`
   backfilled from `created_at`; emails lower-cased; lower-case CHECK added.
4. Create `userrole` and grant ADMIN to every pre-existing account.

Downgrade restores `adminuser` but refuses when any account lacks ADMIN or holds
another role, since the old schema would promote them to administrator.
Original email letter case is not restored.
