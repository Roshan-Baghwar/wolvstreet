# Identity and Authentication

Technical note for Phase 2 Task 02. Product intent lives in
[WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md](WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md);
this document only describes how identity is implemented.

## Rule

**Identity is not product membership.** A `UserAccount` says who someone is
and how they sign in. Being an Academy participant, Lab member, Floor
participant or Mind client is owned by each product's domain and must not be
added to the identity table or to the auth primitives.

How a product domain attaches its own participant record to an identity
(a `user_id` foreign key on the domain's own table) is described in
[identity-product-participant-boundary.md](identity-product-participant-boundary.md).
No product domain is attached yet: the legacy Academy `Student` link was
retired in the Phase 2 Task 10 clean-slate reset.

## Model

| Table | Purpose | Columns |
|---|---|---|
| `useraccount` (`UserAccount`) | The single WOLVSTREET identity and its v1 profile | Identity: `id` UUID PK, `email` (unique, stored lower-case, `ck_useraccount_email_lowercase`), `hashed_password` (bcrypt), `status` (`accountstatus`: PENDING_VERIFICATION, ACTIVE, SUSPENDED, DEACTIVATED), `email_verified_at` (nullable; NULL = unverified; `ck_useraccount_status_email_verification`), `created_at`, `updated_at`. Profile: `full_name` |
| `userrole` (`UserRole`) | Global operator roles held by a user | PK (`user_id` → `useraccount.id`, `role` `identityrole`: STAFF, MENTOR, ADMIN), `created_at` |
| `legal_consent` (`LegalConsent`) | Append-only record of accepted legal document versions | `id` UUID PK, `user_id` → `useraccount.id` (no `ON DELETE`), `document_type` (`legaldocumenttype`: TERMS_OF_SERVICE, PRIVACY_POLICY), `document_version` (≤ 64, not blank), `accepted_at`; index (`user_id`, `document_type`, `accepted_at`) |
| `email_verification_token` (`EmailVerificationToken`) | Single-use email-ownership secrets | `id` UUID PK, `user_id` → `useraccount.id` (`ON DELETE CASCADE`, indexed), `token_hash` (hex SHA-256, unique), `created_at`, `expires_at` (`ck_email_verification_token_expiry`: after `created_at`), `consumed_at` (nullable) |

### Status

`status` is the identity lifecycle state of
[the Layer 1 architecture](WOLVSTREET_Layer1_Authentication_Identity_Architecture.md) §5
(D-11, D-19). It is NOT NULL with no database default, so a row can only be
created with an explicit status (the ORM default is PENDING_VERIFICATION: fail
closed). Only ACTIVE may authenticate: `UserAccount.is_active` is
`status == ACTIVE`, so any other value is treated as inactive. SUSPENDED and
DEACTIVATED identities are kept; their existing tokens stop working
immediately. DEACTIVATED replaces the former DISABLED (revision
`38eeed05f0b0`). No suspend, restore or deactivate operation exists yet.

### Email verification

`email_verified_at` records when the address was proven, and the lifecycle
state follows it: `ck_useraccount_status_email_verification` keeps a
PENDING_VERIFICATION identity unverified and an ACTIVE one verified (SUSPENDED
and DEACTIVATED are not constrained, so an identity disabled before it ever
verified migrated intact). Signing in and using a token both require
`UserAccount.can_authenticate` (`is_active` **and** `email_verified`), so a
SUSPENDED or DEACTIVATED identity stays locked out however its address was
verified.

- Self-registered identities start PENDING_VERIFICATION. Identities
  provisioned by an operator (`create_user`, `create_admin`) are vouched for
  by that operator and start verified and ACTIVE
  (`create_user(..., email_verified=False)` opts out).
  Revision `3ae223a8368d` marked every pre-existing account verified as of its
  `created_at`, since none could have self-registered.
- Tokens (`issue_email_verification_token`) are `secrets.token_urlsafe(32)`
  (256 bits). Only the SHA-256 digest is stored; with that much entropy an
  unsalted digest cannot be reversed. They expire after
  `EMAIL_VERIFICATION_TTL` (24 hours). Issuing a new token deletes the
  account's unconsumed ones, so only the newest works.
- `verify_email` consumes the token (`consumed_at`) under a row lock and sets
  `email_verified_at`. The token alone identifies the account. Unknown,
  expired and consumed tokens all raise the same `EmailVerificationFailed` and
  write nothing. Verification moves a PENDING_VERIFICATION identity to
  ACTIVE and leaves any other state unchanged; it grants no role, creates no
  session and creates no product record.
- Retention: token rows are disposable. They go with their account, and
  consumed or expired rows may be purged (no purge job exists yet). The
  durable record is `email_verified_at`.

### Roles

| Role | Meaning |
|---|---|
| STAFF | Operational authority where an endpoint explicitly accepts it. No route uses it yet. |
| MENTOR | Mentoring/instructor capability where an endpoint explicitly requires it. No route uses it yet. |
| ADMIN | Platform-wide administrative authority (every admin route; none is mounted in the foundation yet). |

Full semantics and the authorisation layering are in
[authorization-boundaries.md](authorization-boundaries.md).

An identity may hold **no roles**; that is valid and is the normal state of
an ordinary participant. The generic MEMBER role is retired (D-19): revision
`38eeed05f0b0` removed it from `identityrole` and deleted its grants. Roles
are never implied: `create_user` grants exactly the roles it is given, and
ADMIN is granted only by `create_admin` or an explicit call. Product
participation is recorded separately in the product's own domain.

A user may hold several roles (e.g. STAFF and MENTOR). Roles are **not
hierarchical**: ADMIN does not imply STAFF or MENTOR. An endpoint lists every
role it accepts.

### Email

Emails are the login identifier, stored lower-case (DB CHECK). New identities
created through `create_user` / `create_admin` must pass `EmailStr` validation,
which also rejects reserved domains such as `.invalid`. Stored rows are **not**
re-validated on output: `/auth/me` returns `email` as a plain string so that
historical rows written directly by verifier scripts (e.g.
`…@example.invalid`, password hash `x`) cannot turn identity resolution into a
500. JSON login keeps `EmailStr` input validation; such rows should be
disabled operationally.

Accounts are created by self-registration within a product workflow (below),
or provisioned by `python -m app.scripts.create_admin` (ADMIN) or
`app/services/identity.py` (`create_user`, `grant_role`, `revoke_role`). ADMIN,
STAFF and MENTOR are never obtainable through the API.

## Identity acquisition for product workflows

WOLVSTREET provides system-wide identity acquisition for authenticated product
workflows. `POST /auth/register` is an identity-domain **capability**: the
platform can acquire a new WOLVSTREET identity when a workflow that needs one
(Academy event registration first; later Lab application, Floor access and
others) asks for it. It is **not** a public signup website. The public site
stays institution-first, with no global `Sign Up | Log In` call to action, and
authentication is contextual to the action that requires identity (Product
Architecture v2 §48.1).

Authentication is system-wide even though product participation is
domain-specific. The account belongs to WOLVSTREET, not to the product that
prompted it. Registration creates a `UserAccount` and nothing else: Academy
participation still starts with the first Academy registration, and Lab
membership with Lab admission. This resolves Academy OQ-1 at the
architectural/identity level (option (a): identity-domain self-registration).
Self-service launch still depends on the deferred items below.

```
POST /api/v1/auth/register      {email, password, full_name} → 202 {verification_required: true, detail}
POST /api/v1/auth/verify-email  {token}                      → 200 {email_verified: true}
                                                               400 Invalid or expired verification token
```

- `register_account` (`app/services/identity.py`) creates a
  PENDING_VERIFICATION identity holding no role and stages one verification
  token. It does not yet record Terms/Privacy acceptance: `legal_consent`
  exists, but capturing consent at registration is a later phase. Unknown request fields (`roles`, `status`, …) are
  rejected with 422, not ignored.
- **No account enumeration:** an address that already has an account gets the
  same 202 body after the same bcrypt cost. The existing account is not
  modified and no token is issued. A registration that loses a race to the
  unique email index gets the same answer.
- The response carries no token, identifier or role, and does not suggest the
  account can sign in. Input errors are 422 and describe only the input.
- **Password policy (self-registration):** 12+ characters, at most 72 UTF-8
  bytes (bcrypt's limit: refused rather than silently truncated), not blank,
  not the email address. No composition rules (NIST SP 800-63B style).
  `full_name` is 1–200 characters after trimming. The existing `create_admin`
  script keeps its own rules.
- **Email delivery is deferred.** `register_account` returns the plaintext
  token in `Registration.verification_token` as the hand-off point for a
  future notification task. The route discards it. It is never returned,
  logged or stored in plaintext. Until delivery exists, tests and operators
  obtain tokens through the service (`register_account` /
  `issue_email_verification_token`), never through the public API.

### Deferred security and product follow-ups

- **Abuse protection:** no rate limiting, CAPTCHA, disposable-address checks
  or signup throttling. Registration abuse is **not** solved by this change,
  and these must land before any self-service workflow (e.g. Academy
  registration) launches.
- **Email delivery** and a **resend-verification** flow. Until then an address
  squatted by an unverified registration cannot be reclaimed through the API.
  Resend and password reset are the intended remedy.
- **Password reset**, **MFA**, **OAuth/social login**: not implemented.
- **Breached-password screening** (e.g. a k-anonymity lookup) is not part of the policy.
- **Token purge job** for consumed/expired `email_verification_token` rows.
- **Email change** does not exist. If added, it must withdraw outstanding
  tokens and re-verify the new address.
- Academy's admin "register a user on their behalf" checks `is_active`
  (`app/services/academy_participants.py`). Unverified registrants are now
  PENDING_VERIFICATION, not ACTIVE, so they are refused (architecture C-12).

## Authentication

```
POST /api/v1/auth/login  {email, password}   ─┐
POST /api/v1/auth/token  (OAuth2 form)        ├─► JWT (HS256, sub=user id, exp) ─► Authorization: Bearer
GET  /api/v1/auth/me     → {id, email, full_name, status, roles}
```

- Any **active, email-verified** identity can sign in; login does not look at roles.
- Unknown email, wrong password, disabled account and unverified account all
  return the same `401 Incorrect email or password`; unknown emails still run
  a bcrypt verify.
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
access module, layered after these dependencies (none is built yet; the
V2 Academy and Lab domains add their own). Do not add `require_lab_user`-style
primitives to `deps.py`. See [authorization-boundaries.md](authorization-boundaries.md).

The admin console (`frontend/src/auth/adminSession.js`) only keeps a session
whose `/auth/me` profile is active and includes `admin`.

## Schema

`useraccount`, `userrole` and their enum types are created by the V2
foundation baseline revision `67d220efa493` — the root of the active Alembic
lineage since the Phase 2 Task 10 clean-slate reset. The identity tables keep
the shape Task 02 established; they were not redesigned. The additive revision
`3ae223a8368d` adds `useraccount.email_verified_at` and
`email_verification_token` (no new enum, trigger or function). Revision
`38eeed05f0b0` establishes the Layer 1 identity foundation: it replaces
`accountstatus` and `identityrole` with their target labels (mapping existing
rows; see the revision docstring), adds
`ck_useraccount_status_email_verification`, and creates `legal_consent` with
the `legaldocumenttype` enum. No trigger or function.

The earlier migration `a3f1c9e7b2d4` (which renamed the legacy `adminuser`
table to `useraccount` and introduced `userrole`) belonged to the retired
legacy lineage and survives in Git history only. Databases are provisioned
from empty; see [database-provisioning.md](database-provisioning.md).
