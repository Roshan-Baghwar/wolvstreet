# Identity and Authentication

Implementation-state note for Layer 1 identity and authentication (first
written for Phase 2 Task 02; reconciled 2026-10-06, `dev` after PR #82;
updated 2026-10-07 for slice 1 of the V2 pending-registration lifecycle and
2026-10-08 for slice 4, pending cleanup; 2026-10-09 for the browser contract
surface, Issue #94, and for the frontend lifecycle, Issue #98). It
describes **what the code does today**. The target architecture is the
[Layer 1 Authentication & Identity Architecture](WOLVSTREET_Layer1_Authentication_Identity_Architecture.md),
whose locked decisions D-01 to D-53 win wherever this note differs; its §13.1
maps current vs target. Product intent lives in
[WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md](WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md).

## Implementation state at a glance

| Label | Scope | Sections below |
|---|---|---|
| **IMPLEMENTED V2** | Identity model and lifecycle states, roles, credentials (Argon2id, policy, breach check), server-side sessions, cookie authentication, login/logout/me, login throttling, Origin + Fetch Metadata request security, pending-identity login refusal, password change, session concurrency protections; **pending-registration lifecycle slice 1**: registration with consent capture and a request-level limit, registration restart with its verification-email abuse control (cooldown and committed-intent budget), the durable verification-email intent (originating-transaction side of the outbox), credential-bound email verification with its D-20 consent guard and its throttle; **slice 2**: the security-email worker (send-time tokens, lease and attempt fence, retries, deadline) and the provider abstraction, without a vendor adapter; **slice 3**: verification-email resend and the D-48 bounded overlap; **slice 4**: D-17 pending cleanup; **browser contract surface** (Issue #94): consent-version discovery, the `/auth/verify` link, stable error codes, validation errors that do not echo input; **password reset backend (G-2A)**: request and completion endpoints, reset tokens, the worker's reset purpose, invalidation hooks; **ADMIN identity lifecycle backend (G-3A)**: exact-address lookup, read, suspend and restore | *Browser error contract*, *Model*, *Authentication*, *Server-side sessions*, *Password credentials*, *Authorisation primitives*, *Email verification*, *Registration and verification*, *Security-email delivery*, *Resend and token overlap*, *Pending cleanup*, *Password reset*, *ADMIN identity lifecycle* |
| **IMPLEMENTED (frontend)** | The browser lifecycle on the application host (Issue #98): sign-in, `/auth/me` session restoration, sign-out, the D-18 return-intent module, intent-gated registration with consent discovery, check-email and resend, verification at `/auth/verify`; the D-18 Academy event-registration destination with end-to-end resumption (Issue #106 Slice D-b); the ADMIN identity lifecycle console screen (G-3B, Issue #142) | *Frontend lifecycle*, *ADMIN identity lifecycle* |
| **ARCHITECTURE / TARGET** | What remains of the target: the production transactional email vendor adapter (D-22; vendor selection deferred); publication of the Academy participation policy, without which registration stays closed in production (wording review pending) | *Remaining target lifecycle* |
| **DEFERRED / OPEN** | Password reset pages (G-2B), MFA, passkeys, social login, email change and others | *Deferred and separate* |
| **LEGACY / RETIRED** | JWT, bearer tokens, `/auth/token`, CORS, bcrypt, `ACTIVE`/`DISABLED`, the `MEMBER` role, ACTIVE-unverified self-registration | Mentioned only where they explain a migration |

## Rule

**Identity is not product membership.** A `UserAccount` says who someone is
and how they sign in. Being an Academy participant, Lab member, Floor
participant or Mind client is owned by each product's domain and must not be
added to the identity table or to the auth primitives.

How a product domain attaches its own participant record to an identity
(a `user_id` foreign key on the domain's own table) is described in
[identity-product-participant-boundary.md](identity-product-participant-boundary.md).
The V2 Academy domain is attached through its own `AcademyParticipant`
record (Phase 3); the legacy Academy `Student` link was retired in the Phase 2
Task 10 clean-slate reset.

## Model

| Table | Purpose | Columns |
|---|---|---|
| `useraccount` (`UserAccount`) | The single WOLVSTREET identity and its v1 profile | Identity: `id` UUID PK, `email` (unique, stored lower-case, `ck_useraccount_email_lowercase`), `hashed_password` (Argon2id PHC string, the only scheme — see *Password credentials*), `status` (`accountstatus`: PENDING_VERIFICATION, ACTIVE, SUSPENDED, DEACTIVATED), `email_verified_at` (nullable; NULL = unverified; `ck_useraccount_status_email_verification`), `created_at`, `updated_at`. Profile: `full_name` |
| `userrole` (`UserRole`) | Global operator roles held by a user | PK (`user_id` → `useraccount.id`, `role` `identityrole`: STAFF, MENTOR, ADMIN), `created_at` |
| `legal_consent` (`LegalConsent`) | Append-only record of accepted legal document versions | `id` UUID PK, `user_id` → `useraccount.id` (no `ON DELETE`; deleted explicitly only by pending cleanup), `document_type` (`legaldocumenttype`: TERMS_OF_SERVICE, PRIVACY_POLICY), `document_version` (≤ 64, not blank), `accepted_at`; index (`user_id`, `document_type`, `accepted_at`) |
| `security_email_intent` (`SecurityEmailIntent`) | Durable security-email outbox: one row per committed decision to send a security email (D-51, D-52) | `id` UUID PK, `user_id` → `useraccount.id` (`ON DELETE CASCADE`), `purpose` (constrained VARCHAR: `EMAIL_VERIFICATION`), `state` (constrained VARCHAR: `PENDING`, `SENT`, `FAILED`, `CANCELLED`), `created_at`, `send_deadline` (after `created_at`), `attempt_count` (≥ 0), `next_attempt_at` (set exactly while `PENDING`), `finished_at` (set exactly when terminal, not before `created_at`), `failure_class` (`PERMANENT`/`RETRIES_EXHAUSTED`, set exactly when `FAILED`); partial unique index `uq_security_email_intent_unsent` on (`user_id`, `purpose`) where `PENDING`; index (`user_id`, `purpose`, `created_at`); partial index `ix_security_email_intent_due` on `next_attempt_at` where `PENDING` (the worker's scan, revision `5c8e2a7d4f19`). While `PENDING`, `next_attempt_at` is the earliest next claim or the live attempt's lease, and `attempt_count` counts committed attempts (one token each) and is the worker's fence. No token, URL, body, recipient or credential column |
| `email_verification_token` (`EmailVerificationToken`) | Single-use email-ownership secrets, generated at send time | `id` UUID PK, `user_id` → `useraccount.id` (`ON DELETE CASCADE`, indexed), `intent_id` → `security_email_intent.id` (`ON DELETE CASCADE`, indexed; the issuance, D-52.3), `token_hash` (hex SHA-256, unique), `created_at`, `expires_at` (`ck_email_verification_token_expiry`: after `created_at`), `consumed_at` (nullable) |
| `auth_session` (`AuthSession`) | Server-managed browser sessions (Phase 03A, active since 03B; see *Server-side sessions*) | `id` UUID PK, `user_id` → `useraccount.id` (`ON DELETE CASCADE`), `token_hash` (lowercase hex SHA-256, unique, `ck_auth_session_token_hash_sha256_hex`), `created_at`, `last_seen_at`, `absolute_expires_at`, `revoked_at` + `revoked_reason` (both NULL or both set; reason is a constrained VARCHAR); partial index on `user_id` where unrevoked; index on `absolute_expires_at` |
| `login_throttle` (`LoginThrottle`) | Abuse-control counters: login (Phase 03B, D-41) and the current-password check of password change (Phase 03C) | `key_hash` PK (64 lowercase hex: HMAC-SHA256 of the throttle key, `ck_login_throttle_key_hash_hmac_hex`), `window_started_at` (indexed), `attempts` (≥ 1). No email address or IP is stored |

### Status

`status` is the identity lifecycle state of
[the Layer 1 architecture](WOLVSTREET_Layer1_Authentication_Identity_Architecture.md) §5
(D-11, D-19). It is NOT NULL with no database default, so a row can only be
created with an explicit status (the ORM default is PENDING_VERIFICATION: fail
closed). Only ACTIVE may authenticate: `UserAccount.is_active` is
`status == ACTIVE`, so any other value is treated as inactive. SUSPENDED and
DEACTIVATED identities are kept; their existing sessions stop working
immediately. DEACTIVATED replaces the former DISABLED (revision
`38eeed05f0b0`). `app/services/identity.py` provides the transitions:
`suspend_identity` (ACTIVE → SUSPENDED) and `deactivate_identity`
(ACTIVE → DEACTIVATED) lock the identity row and revoke every session and
reset proof in the same transaction; `restore_identity` (SUSPENDED → ACTIVE)
revives neither. Other transitions raise `IdentityTransitionError`. An ADMIN
can suspend and restore through the API (see "ADMIN identity lifecycle"
below); deactivation has no route.

### Email verification (IMPLEMENTED V2 — credential-bound, D-53)

`email_verified_at` records when the address was proven, and the lifecycle
state follows it: `ck_useraccount_status_email_verification` keeps a
PENDING_VERIFICATION identity unverified and an ACTIVE one verified (SUSPENDED
and DEACTIVATED are not constrained, so an identity disabled before it ever
verified migrated intact). Signing in and using a session both require
`UserAccount.can_authenticate` (`is_active` **and** `email_verified`), so a
SUSPENDED or DEACTIVATED identity stays locked out however its address was
verified.

- Self-registered identities start PENDING_VERIFICATION. Identities
  provisioned by an operator (`create_user`, `create_admin`) are vouched for
  by that operator and start verified and ACTIVE
  (`create_user(..., email_verified=False)` stages a bare pending identity for
  fixtures; public registration goes through `apply_registration`).
  Revision `3ae223a8368d` marked every pre-existing account verified as of its
  `created_at`, since none could have self-registered.
- **Tokens are not generated by registration** (D-52.1). Registration commits
  a verification-email *intent*; the security-email worker generates each
  token at send time (see *Security-email delivery*) —
  `secrets.token_urlsafe(32)`, only the SHA-256 digest stored, linked to its
  intent (`intent_id`, one issuance per intent, D-52.3), lifetime
  `EMAIL_VERIFICATION_TOKEN_LIFETIME_SECONDS` (30 minutes, D-49), shortened
  only by the D-48 overlap cap (see *Resend and token overlap*). The
  worker's T1 is the only production code path that creates tokens; tests
  about verification rather than delivery use the shortcut
  `tests/identity_helpers.py::issue_verification_token`.
- **Two proofs (D-53).** Activation needs a valid, unconsumed, unexpired token
  **and** the identity's current candidate password. `prepare_email_verification`
  reads the token and identity, ends the read transaction and runs Argon2id
  with nothing open (also for unknown tokens, so every failure costs the
  same). `apply_email_verification` then locks the `UserAccount` row `FOR
  UPDATE` (the D-36 anchor) **before** the token row, re-checks that the
  identity is still PENDING_VERIFICATION with the very hash that was verified,
  locks and re-checks the token, consumes it, sets `email_verified_at` and
  ACTIVE — refusing an identity without recorded Terms **and** Privacy
  acceptance (D-20; e.g. one registered before consent was captured, which
  can recover only through a restart, which records it) — deletes the
  identity's other unconsumed tokens and cancels its
  unsent verification intents (D-52.2) — one transaction. Every failure
  (unknown, expired, consumed or superseded token; wrong or superseded
  password; identity not pending) is the same `EmailVerificationFailed` and
  writes nothing. A SUSPENDED or DEACTIVATED identity is never changed.
  Verification grants no role, creates **no session** (D-18) and no product
  record; the user signs in through normal login.
- **Throttle.** Each attempt is counted per client IP
  (`record_email_verification_attempt`, `EMAIL_VERIFICATION_THROTTLE_MAX_ATTEMPTS_PER_IP`,
  default 20 per `LOGIN_THROTTLE_WINDOW_SECONDS`) in its own committed
  transaction before any verification, reusing the D-41 counter table.
- Retention: token rows are disposable. They go with their identity or
  intent, and consumed or expired rows may be purged (no purge job exists
  yet). The durable record is `email_verified_at`.

### Roles

| Role | Meaning |
|---|---|
| STAFF | Operational authority where an endpoint explicitly accepts it. No route uses it yet. |
| MENTOR | Mentoring/instructor capability where an endpoint explicitly requires it. No route uses it yet. |
| ADMIN | Platform-wide administrative authority; authorises every admin route (today the Academy admin API and the identity admin API, `get_current_admin`) and the admin console. |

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

`grant_role` and `revoke_role` lock the identity row first (D-36). Granting or
removing ADMIN also revokes every session of the identity (reason
`PRIVILEGE_CHANGE`), so it signs in afresh under its new idle timeout; STAFF
and MENTOR changes leave sessions alone.

### Email

Emails are the login identifier, stored lower-case (DB CHECK). New identities
created through `create_user` / `create_admin` must pass `EmailStr` validation,
which also rejects reserved domains such as `.invalid`. Stored rows are **not**
re-validated on output: `/auth/me` returns `email` as a plain string so that
historical rows written directly by verifier scripts (e.g.
`…@example.invalid`, password hash `x`) cannot turn identity resolution into a
500. JSON login keeps `EmailStr` input validation; such rows should be
disabled operationally.

Accounts are created by self-registration, on its own or within a product
workflow (below),
or provisioned by `python -m app.scripts.create_admin` (ADMIN) or
`app/services/identity.py` (`create_user`, `grant_role`, `revoke_role`). ADMIN,
STAFF and MENTOR are never obtainable through the API.

## Registration and verification (IMPLEMENTED V2 — pending-lifecycle slice 1)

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
Self-service launch still depends on the remaining target lifecycle below
(email delivery above all) and on the legal pages (architecture C-21).

```
GET  /api/v1/auth/registration-terms                                 → 200 {terms_of_service_version,
                                                                            privacy_policy_version}
                                                                       503 registration_unavailable
POST /api/v1/auth/register      {email, password, full_name,
                                 accepted_terms_of_service_version,
                                 accepted_privacy_policy_version}   → 202 {verification_required: true, detail}
                                                                       422 invalid_email · invalid_full_name ·
                                                                           consent_version_mismatch · password_rejected
                                                                       429 registration_throttled
POST /api/v1/auth/verify-email  {token, password}                    → 200 {email_verified: true}
                                                                       400 verification_failed (one generic failure)
                                                                       429 email_verification_throttled
```

Error bodies follow the *Browser error contract* below.

- **Request-level limit first (D-50).** The route counts the request per
  client IP (`record_registration_attempt`,
  `REGISTRATION_THROTTLE_MAX_ATTEMPTS_PER_IP`, default 20 per
  `LOGIN_THROTTLE_WINDOW_SECONDS`, the D-41 counter table) and commits that
  on its own **before** `prepare_registration` validates, screens or hashes
  anything; over the limit is `429 registration_throttled`, the same for
  every address.
- **Two steps, D-39 pattern.** `prepare_registration` validates and normalises
  the request, checks the consent versions, screens the candidate password
  (policy, breached passwords) and hashes it with Argon2id — no database
  access. `apply_registration` then runs one short transaction: it reads the
  identity for the address `FOR UPDATE` (the D-36 anchor) and
  - **no identity** → creates a PENDING_VERIFICATION identity holding the
    candidate hash, no role;
  - **PENDING_VERIFICATION** → **registration restart** (D-53), only if the
    per-identity verification-email abuse control allows it (below); then it
    replaces the
    candidate credential (`hashed_password`) and `full_name`, deletes the
    identity's unconsumed verification tokens and cancels its unsent
    verification intents (D-52.2); `created_at` — the start of the 7-day
    pending lifetime, `pending_cleanup_deadline` — is **not** changed;
  - **any other state** → changes nothing (not a restart).

  The first two also append two `legal_consent` rows (D-20) and commit one new
  `PENDING` verification-email intent, in the same transaction. The candidate
  credential, consent, token invalidation and intent therefore commit or roll
  back together; there is never an identity change without its intent.
- **Legal consent (D-20, C-10).** The request must carry the currently
  published versions (`TERMS_OF_SERVICE_VERSION`, `PRIVACY_POLICY_VERSION`
  settings); a mismatch is `422 consent_version_mismatch`. While either
  setting is empty (the default: no legal page is published yet, C-21) no
  registration is accepted. Every accepted registration, including a
  restart, records its acceptance.
- **Consent discovery (Issue #94).** `GET /auth/registration-terms` is how a
  browser learns the versions: public, unauthenticated, `no-store`, and it
  returns exactly the two version strings, with no other configuration and
  no identity data. While either is unpublished it fails closed with
  `503 registration_unavailable`, so a registration form never looks usable
  when no registration can succeed. The browser sends back exactly the
  strings it received; after a `consent_version_mismatch` (the versions
  changed meanwhile) it fetches them again and asks for acceptance again.
  The supported flow calls it from the application host; it is a safe
  method, so the Origin guard does not restrict it to that host. The
  published legal pages and these settings must change together
  (operational discipline, not code).
- **No account enumeration:** new, restarted and unchanged registrations get
  the same 202 body after the same screening and hashing cost. A registration
  that loses the insert race to the unique email index is rolled back and
  applied once more, which finds the winner's identity (so it becomes a
  restart); a second integrity failure is a server error with nothing changed.
- **No token, no email, no session.** Registration generates no token (D-52.1)
  and sends nothing synchronously; the intent is the hand-off to the
  security-email worker. The response carries no token, identifier or role. Input errors are
  422 with an input-only code (`invalid_email`, `invalid_full_name`,
  `consent_version_mismatch`, `password_rejected`) and describe only the
  input, never an account. Unknown request fields (`roles`, `status`,
  …) are rejected, not ignored.
- **Password policy:** see *Password credentials* below. It applies to every
  candidate credential, restarts included, and to `create_admin`. `full_name`
  is 1–200 characters after trimming.
- **Intent rows** (`app/services/security_email.py`): `create_intent` stages a
  `PENDING` intent with `send_deadline = created_at +
  SECURITY_EMAIL_SEND_DEADLINE_SECONDS` (default 1 hour, operational) and
  `next_attempt_at = created_at`; `cancel_unsent_intents` moves `PENDING` rows
  to `CANCELLED` (rows are kept: the future D-50 budget counts committed
  intents, D-52.5). Timestamps are taken after the identity lock is acquired,
  and `finished_at` is clamped to never precede `created_at`.
- **Restart abuse control (D-49, D-50, D-52.5, D-53).**
  `verification_intent_allowed` (`app/services/security_email.py`) is the one
  per-identity gate for new verification-email intents: it refuses within
  `EMAIL_VERIFICATION_COOLDOWN_SECONDS` (default 60, D-49) of the identity's
  latest verification intent, and once `EMAIL_VERIFICATION_BUDGET` intents
  (default 5) were committed within the last
  `EMAIL_VERIFICATION_BUDGET_WINDOW_SECONDS` (default 3600). It counts
  committed intents in **every** state — the initial registration's, every
  restart's, cancelled, sent and failed ones — so nothing is refunded. A
  restart consults it under the identity lock **before changing anything**;
  a refusal (`RegistrationOutcome.REFUSED`) changes no credential, name,
  token, intent, consent row or deadline, and gets the same 202. Concurrent
  restarts are judged one after another against each other's committed
  intents. A new registration has no history and is limited only by the
  request-level counter. Resend uses the same gate (see *Resend and token
  overlap*).
- Academy's admin "register a user on their behalf" checks `is_active`
  (`app/services/academy_participants.py`). Unverified registrants are
  PENDING_VERIFICATION, not ACTIVE, so they are refused (architecture C-12).

## Security-email delivery (IMPLEMENTED V2 — slice 2, without a vendor adapter)

`app/services/security_email_worker.py` processes due `PENDING` intents
following the agreed
[delivery processing protocol](WOLVSTREET_Security_Email_Delivery_Processing_Protocol_Discussion.md)
(§14, P-1 to P-15). An attempt has three steps:

- **T1, `prepare_attempt`.** One short transaction:
  1. Lock the identity `FOR UPDATE` (D-36), then lock and re-read the intent.
  2. Skip unless the intent is `PENDING` and due (`next_attempt_at <= now`).
  3. Finish the intent if it may no longer send:
     - identity not `PENDING_VERIFICATION` or without D-20 consent →
       `CANCELLED`;
     - deadline passed or attempt limit reached → `CANCELLED` with no
       attempt, otherwise `FAILED/RETRIES_EXHAUSTED`.
  4. Otherwise claim one attempt: `attempt_count + 1` (the fence),
     `next_attempt_at = now + SECURITY_EMAIL_LEASE_SECONDS` (the lease), and
     insert one token's digest, bound to the intent.
  5. Commit.
- **Provider.** Only after T1's commit is confirmed is the message built
  in memory. The recipient comes from the locked identity, and the link is
  `APP_ORIGIN/auth/verify#token=...` (`VERIFICATION_LINK_PATH`): a frontend
  route on the application host (architecture §6.2), whose page submits the
  token and the password to `POST /auth/verify-email`. The message is submitted with no
  transaction open and no lock held. If T1's commit fails or its outcome is
  unknown, the plaintext is discarded unsent.
- **T2, `record_outcome`.** Locks only the intent row and changes nothing
  unless it is still `PENDING`, so the first terminal write wins and a
  cancellation is never undone:
  - Accepted → `SENT`, whichever attempt reports it.
  - Permanent → `FAILED/PERMANENT`, only for the current fence.
  - Retryable or unknown → a retry at `now + backoff` (exponential from
    `SECURITY_EMAIL_RETRY_BASE_SECONDS`, capped at
    `SECURITY_EMAIL_RETRY_MAX_SECONDS`, jittered), only for the current
    fence. If no retry can run before the deadline or within
    `SECURITY_EMAIL_MAX_ATTEMPTS`, the intent becomes
    `FAILED/RETRIES_EXHAUSTED` instead.

Further behaviour:

- **Crash recovery.** A crash at any point is recovered by the lease. The
  next attempt sends a fresh token of the same issuance, and earlier tokens
  stay valid until they expire or are consumed (D-52.3). Delivery is
  at-least-once (D-51).
- **Token validity ignores the intent.** Verification never consults the
  intent; it checks the token and the current candidate credential (D-53).
- **Provider abstraction** (`app/services/security_email_delivery.py`). It
  has four outcomes:
  - `ACCEPTED`;
  - `RETRYABLE`;
  - `PERMANENT`, which includes invalid provider configuration (D-51);
  - `UNKNOWN`, which is retried like `RETRYABLE` and keeps its token.

  A provider that raises is treated as `UNKNOWN`. Provider idempotency is
  not used.
- **Time bound (P-7): the adapter owns it.** `send(message, *, timeout)`
  receives `SECURITY_EMAIL_PROVIDER_TIMEOUT_SECONDS`, which is validated at
  startup to be at most half the lease. The adapter must apply it to every
  blocking step (DNS, connect, TLS, write, read) and return within it: as
  `RETRYABLE` if nothing was sent, `UNKNOWN` once the request may have left.
  The worker cannot abort an adapter's network I/O and does not try. It
  passes the bound, measures the call, and logs
  `security_email.provider_overran` if an adapter overruns. An overrun is not
  a delivery outcome and never a safety problem, because T2 is fenced and
  conditional on `PENDING`. Past the lease it can cost a duplicate email.
  Every network adapter's tests must pass
  `tests/security_email_helpers.py::check_send_is_bounded`, which points it at
  a local server that accepts connections and never answers.
- **Logs.** They carry intent ids, attempt numbers, outcomes and coarse
  reason codes. They never carry a token, digest, URL, body or recipient.
- **Running it.** `run_worker` loops `process_due_intents`. Any number of
  workers may run, because T1 serialises them.
  `python -m app.scripts.security_email_worker` runs it with the configured
  provider. No vendor adapter exists (D-22), so outside development and test
  it **refuses to start**, and no real inbox receives anything (architecture
  C-20). In development and test it can use the local SMTP catcher provider
  (below).
- **Local SMTP catcher provider** (`services/security_email_local_smtp.py`,
  Issue #90 task B, protocol Q12): a real `SecurityEmailProvider` that hands
  the email to an SMTP catcher such as Mailpit on this machine, so the
  worker runs end to end without a vendor.
  - *Envelope (fail closed).* `SECURITY_EMAIL_LOCAL_SMTP_ENABLED=true`
    (default off), `ENVIRONMENT` explicitly set to `development` or `test`
    (the unset default does not count), `SECURITY_EMAIL_LOCAL_SMTP_HOST` a
    loopback IP or exactly `localhost`, and `SECURITY_EMAIL_LOCAL_SMTP_SENDER`
    a plain address. `Settings` refuses anything else at startup, so a
    staging or production process with it enabled does not start at all;
    the provider re-checks when built. A catcher reached by a Docker
    service name is outside the envelope on purpose: publish its SMTP port
    on `127.0.0.1` (for example Mailpit's 1025) and set
    `SECURITY_EMAIL_LOCAL_SMTP_PORT`. No TLS or authentication: the
    connection never leaves the machine.
  - *Classification by stage.* Refused connection, or no answer before the
    DATA terminator: `RETRYABLE`. A 4xx reply at any stage: `RETRYABLE`; a
    5xx: `PERMANENT`. Another unexpected reply before the terminator:
    `RETRYABLE`. After the terminator was sent, a 2xx is `ACCEPTED`, and a
    timeout, a lost connection or an unexpected reply is `UNKNOWN`. A
    message that cannot be encoded safely (e.g. a line break in a header) is
    `PERMANENT` and nothing is sent.
  - *Time bound (P-7).* Every socket operation gets the time left, and a
    watchdog shuts the socket down at the overall deadline, so slow or
    trickling replies cannot stretch an attempt. The EHLO name is fixed,
    which avoids the DNS lookup of the local host name smtplib otherwise
    makes outside any timeout.
  - *Secrecy.* The catcher stores the delivered email, token included, as a
    real inbox does: that is the delivery destination, not WOLVSTREET-side
    persistence (Q12). The provider logs nothing, keeps smtplib debug
    output off and returns only coarse reason codes.
  - *Tests.* `tests/test_security_email_local_smtp.py`: a scripted SMTP
    server on `127.0.0.1` for every stage and outcome, the time bound
    (including `check_send_is_bounded`), dot-stuffing, secrecy, the
    envelope, and the worker boundary (SENT, then activation with the
    emailed token; UNKNOWN keeps its token and retries; a 5xx recipient
    fails the intent).
- **Deferred.** An operational provider-configuration breaker and alerting
  are deferred. The configuration fault itself is already `PERMANENT`.
  Pruning the tokens of attempts that were definitely not accepted is
  optional hygiene (protocol Q7) and is not done.
- **Tests.** `tests/test_security_email_worker.py` (SQLite) and
  `tests/test_postgres_security_email_worker.py` cover crash boundaries,
  stale fences, cancellation in flight, deadlines, classification and
  concurrent workers.

## Resend and token overlap (IMPLEMENTED V2 — slice 3)

`POST /api/v1/auth/resend-verification` asks for another verification email
for a pending registration (Layer 1 D-48 to D-50, D-52, D-53;
`apply_verification_resend` in `app/services/identity.py`). No migration.

```text
POST /auth/resend-verification {email}   no authentication, no password
  1. count the request per client IP; COMMIT        429 resend_verification_throttled
  2. lock the identity FOR UPDATE, then its unsent verification intent
       no identity / not PENDING_VERIFICATION / no recorded consent  → nothing
       unsent intent that can still send                              → merge: nothing
       shared cooldown/budget gate refuses                            → nothing
       otherwise: finish an exhausted unsent intent (P-12), create a new intent; COMMIT
                                                                     202 one generic answer
```

- **One answer.** Every syntactically valid request gets the same `202`
  body, whatever the address, its state, or what was done. Malformed bodies
  are `422`. Only the per-IP counter
  (`RESEND_VERIFICATION_THROTTLE_MAX_ATTEMPTS_PER_IP`, default 20 per
  `LOGIN_THROTTLE_WINDOW_SECONDS`, its own key namespace) answers `429`, the
  same for every address. The Origin + Fetch Metadata guard applies (D-44).
- **Merge (D-52.2).** A `PENDING` verification intent that the worker could
  still send absorbs the request untouched: waiting for its first attempt, in
  retry backoff, or under a live lease (`next_attempt_at > now`) even past
  its send deadline. `next_attempt_at` (also the lease) and `attempt_count`
  (the fence) are never changed. Merges consume no budget.
- **Exhausted unsent intent (B′).** A `PENDING` intent is not eligible for a
  merge when the worker's T1 would finish it: due (`next_attempt_at <= now`)
  and past its send deadline or `SECURITY_EMAIL_MAX_ATTEMPTS`
  (`intent_exhausted`, shared with the worker). If the gate then allows a new
  intent, the old one is finished exactly as P-12 classifies it
  (`finish_exhausted_intent`: never attempted → `CANCELLED`, attempted →
  `FAILED/RETRIES_EXHAUSTED`) and the new intent is created in the same
  transaction, so at most one intent is ever `PENDING`. If the gate refuses,
  nothing changes and the worker finishes the old intent later.
- **New issuance.** Otherwise, after a `SENT`, `FAILED` or `CANCELLED` intent,
  the gate decides. A new intent is a new issuance and one budget unit;
  finished rows are never modified and never refunded.
- **Never changes** the candidate credential, name, consent, `created_at`
  (so not `pending_cleanup_deadline`), account status or any token. It
  creates no token and no session and calls no provider.
- **D-48 overlap (I-OVL).** One `EMAIL_VERIFICATION` intent is one issuance;
  every token generated while processing it, retries included, belongs to it
  (D-52.3). The issuance materialises in the worker T1 that commits its first
  token (`attempt_count` 0 → 1). That T1, and only that one, sets each
  unconsumed token of the identity belonging to another intent to
  `LEAST(expires_at, now + EMAIL_VERIFICATION_TOKEN_OVERLAP_SECONDS)` (600 s,
  validated never to exceed the token lifetime; `cap_earlier_issuances` in
  the worker). Committing an intent, provider acceptance (`SENT`) and retries
  never shorten a token, and an issuance that never materialises shortens
  nothing. Verification is unchanged: validity stays a property of the token
  row, so either issuance's token activates during the overlap, and
  activation deletes all the others. A registration restart is invalidation,
  not overlap: it deletes every unconsumed token (D-53).
- **Why an older issuance cannot mint later.** Tokens are inserted only by
  T1, under the identity lock, for a `PENDING` intent; intents are created
  only under the identity lock and only when none of the purpose is
  `PENDING` (`uq_security_email_intent_unsent`); a finished intent never
  becomes `PENDING` again. So once an issuance exists, every older one is
  finished for good.
- **Tests.** `tests/test_verification_resend.py` (SQLite) and
  `tests/test_postgres_verification_resend.py` (races of resend against
  resend, T1, T2, verification, restart, B′ and the first-token cap).

## Pending cleanup (IMPLEMENTED V2 — slice 4)

D-17: a `PENDING_VERIFICATION` identity is eligible for removal once `now`
reaches `pending_cleanup_deadline(user)` = `created_at` + 7 days
(`PENDING_IDENTITY_LIFETIME`). No migration.

- **Pass** (`delete_expired_pending_identities(engine, now=None, limit=100)`,
  `app/services/identity.py`): reads up to `limit` candidate ids, oldest
  first (`created_at`, `id`) -- a hint, nothing locked -- then handles each
  in its own short transaction and returns how many it removed. Repeat until
  it returns 0.
- **Per identity** (`delete_expired_pending_identity`): lock the
  `UserAccount` row `FOR UPDATE SKIP LOCKED`; read `now` after the lock;
  re-check `status = PENDING_VERIFICATION`, `email_verified_at IS NULL` and
  `now` ≥ the deadline on the fresh row; delete the identity's `legal_consent`
  rows, its `userrole` rows (their FK does not cascade; a pending identity
  should have none) and the identity. The database cascades remove its
  `security_email_intent` rows (every state), `email_verification_token`
  rows and `auth_session` rows (none should exist). A vanished, locked or
  no-longer-eligible identity is skipped; `login_throttle` rows are not tied
  to identities and are untouched.
- **Consent.** The pending phase's `legal_consent` rows are deleted with the
  identity (architecture §5.2 and §9: D-17 clarification of D-20, ratified
  2026-10-08). This is the only code that deletes consent, and only for an
  identity just re-checked as never activated; consent of identities that
  became `ACTIVE` is never touched (retention deferred).
- **The deadline never moves.** `created_at` is written only when the
  identity is created: restart, resend, intent creation, token issuance and
  worker retries leave it alone (D-53). Eligible is not invalid: until a
  pass removes it, the identity may still verify, and an `ACTIVE` identity is
  never eligible again.
- **Concurrency.** Every competing flow locks the identity row first
  (identity → intent → token, P-14), so whichever commits first wins.
  Cleanup never waits for a held identity lock (it skips, and a later pass
  retries). A verification, resend or T1 waiting behind cleanup finds no
  identity; a registration waiting behind it finds the row gone (READ
  COMMITTED drops a deleted row from `SELECT … FOR UPDATE`) and creates a new
  identity with a new deadline. T2 locks only the intent row: cleanup waits
  for it in the cascade, or T2 waits for cleanup and then changes nothing.
  An email already handed to the provider carries a token that no longer
  exists (delivery protocol §14, case 14).
- **Failures.** A transaction that fails -- for example an unexpected row
  still referring to the identity -- is rolled back alone and logged
  (`identity.pending_cleanup_failed`, identity id and error class only);
  the rest of the pass continues.
- **Invocation.** The maintenance entrypoint runs it (see
  [Maintenance](#maintenance-entrypoint)); nothing schedules that yet. Like
  session and throttle cleanup, it is housekeeping whose timing never affects
  correctness: an overdue pending identity still cannot authenticate (D-45)
  or activate without both proofs (D-53).
- **Tests.** `tests/test_pending_cleanup.py` (SQLite, foreign keys enforced)
  and `tests/test_postgres_pending_cleanup.py` (races against verification,
  restart, resend, T1 and T2 in both orders, a provider call in flight,
  rollback, `SKIP LOCKED`, concurrent passes).

## Password reset (IMPLEMENTED V2 — G-2A, backend only)

D-10 (architecture §6.5), on the security-email outbox and worker (D-52;
Issue #136). There are no frontend pages yet (G-2B), and no vendor adapter, so
no reset email reaches a real inbox outside development and test (C-20).

```
POST /api/v1/auth/password-reset/request   {email}
     → 202 {}    the same status, body and headers for every address and outcome
POST /api/v1/auth/password-reset/complete  {token, new_password}
     → 204       every session revoked (PASSWORD_RESET), this browser's cookie cleared,
                 no session created
       400 password_reset_failed   one body for every unusable token or identity
       422 password_rejected       the token is usable; it is NOT consumed
```

- **Both endpoints** are unauthenticated, application-host only and behind
  the Origin / Fetch Metadata guard (D-44). Each counts the attempt per
  client IP and commits it first, before any identity work (D-41 pattern):
  `PASSWORD_RESET_REQUEST_THROTTLE_MAX_ATTEMPTS_PER_IP` and
  `PASSWORD_RESET_THROTTLE_MAX_ATTEMPTS_PER_IP` (20 per throttle window
  each); over the limit is 429 `password_reset_request_throttled` /
  `password_reset_throttled` with `Retry-After`. Neither counter is keyed by
  address or identity.
- **Request** (`apply_password_reset_request`): one short transaction locks
  the identity `FOR UPDATE`, then its unsent reset intent. Not ACTIVE and
  verified (unknown, pending, suspended, deactivated) → nothing. An unsent
  reset intent that can still send → merge, nothing changes. Otherwise the
  per-identity cooldown and committed-intent budget decide
  (`PASSWORD_RESET_COOLDOWN_SECONDS` 60, `PASSWORD_RESET_BUDGET` 5 per
  `PASSWORD_RESET_BUDGET_WINDOW_SECONDS` 3600; separate from the
  verification-email budget); a refusal changes nothing. Otherwise an
  exhausted unsent intent is finished as P-12 would, and a new
  `PASSWORD_RESET` intent is committed with its own send deadline
  (`PASSWORD_RESET_SEND_DEADLINE_SECONDS`, 15 minutes). No token is
  generated, nothing is sent and no Argon2id runs here.
- **Worker** (`app/services/security_email_worker.py`): the same protocol
  (P-1 to P-15). At send time the identity must still be ACTIVE and
  verified, or the intent is CANCELLED. Each attempt commits one token
  digest into `password_reset_token`, bound to the intent (its issuance),
  living `PASSWORD_RESET_TOKEN_LIFETIME_SECONDS` (60 minutes) from
  generation. The email links to `APP_ORIGIN/auth/reset#token=…` and says
  the link expires in 60 minutes, is single-use, signs the person out
  everywhere and does not sign them in. **Newest issuance wins (I-NEW):**
  the T1 that commits a reset issuance's first token deletes the identity's
  unconsumed reset tokens of every other intent, in that same transaction.
  Queueing an intent invalidates nothing; a T1 that fails invalidates
  nothing; retries never touch their own issuance's tokens (D-52.3). No
  D-48 overlap.
- **Completion**: the schema bounds `token` to a string of at most 1024
  characters; over that bound, when it is the request's only validation
  error, the answer is the same 400 as an unknown token
  (`coded_validation_error` in `app/core/api_errors.py`), otherwise the
  usual 422 list; a missing or non-string token is 422. Within the bound,
  `prepare_password_reset` rejects any token that is not 1–128 base64url
  characters with that same 400, then reads the token and its identity, ends
  the read, and only for a usable token (unconsumed, unexpired, identity
  ACTIVE and verified) screens and hashes the new password with nothing
  open. `apply_password_reset` locks the identity `FOR UPDATE`, re-checks it
  (still ACTIVE and verified, same email and name), locks and re-checks the
  token, consumes it, deletes the identity's other unconsumed reset tokens,
  cancels its unsent reset intents, stores the credential and revokes every
  session. State, roles, verification and participation are untouched; a
  SUSPENDED or DEACTIVATED identity is never reactivated; no session is
  created.
- **Invalidation hooks (D-52.2):** an authenticated password change,
  `suspend_identity` and `deactivate_identity` delete the identity's
  unconsumed reset tokens and cancel its unsent reset intents in their own
  transaction, under the identity lock. A link a worker delivered after
  losing that race is unusable, and a restore never revives one.
- **Separate tokens (Q1):** `password_reset_token` is its own table, so a
  verification token can never be used as a reset token or the reverse.
- **Logs** never carry the token, the link, the email body, the address or
  any password.
- **Tests.** `tests/test_password_reset.py` (SQLite) and
  `tests/test_postgres_password_reset.py` (races of completion against
  completion, password change and suspension; request against the worker's
  T1; concurrent requests), plus the schema, invariants and downgrade in
  `tests/test_postgres_migrations.py`.

## ADMIN identity lifecycle (IMPLEMENTED V2 — G-3A backend, G-3B console)

Issue #140, architecture §5.4, §5.6, §8.1. `app/api/routes/identity_admin.py`
over `admin_suspend_identity` / `admin_restore_identity` in
`app/services/identity.py`. Every route is ADMIN-only (`get_current_admin`):
401 without a valid session, 403 `forbidden` for any other role set (STAFF,
MENTOR and both included).

| Route | Answer |
|---|---|
| `POST /admin/identities/lookup {email}` | 200 the identity whose address equals the trimmed, lower-cased input, in any state; 404 `identity_not_found`. POST so the address never appears in a URL or access log; no list, prefix or partial search; the input is bounded, not syntax-checked, so every stored address is findable |
| `GET /admin/identities/{id}` | 200, or 404 `identity_not_found` |
| `POST /admin/identities/{id}/suspend` | 200 ACTIVE → SUSPENDED |
| `POST /admin/identities/{id}/restore` | 200 SUSPENDED → ACTIVE |

- **Body.** `id, email, full_name, status, roles, email_verified_at,
  created_at, updated_at`; never a credential, session, token or consent.
  `Cache-Control: no-store` (the session cookie is present).
- **Refusals, nothing changed.** 409 `identity_invalid_transition` (not in
  the action's source state: a stale or repeated action is never a silent
  success), 409 `identity_self_target`, 409 `identity_admin_target` (the
  target holds ADMIN, in any state), 404 `identity_not_found`. Deactivation
  has no route (D1).
- **One transaction.** The self-target check runs first. Then both identity
  rows are locked in ascending id order — the actor `FOR SHARE`, the target
  `FOR UPDATE` — so two administrators acting on each other queue rather
  than deadlock. The actor is re-checked under its lock: still ACTIVE and
  verified, the request's own session still valid by the canonical rule —
  unrevoked, before its absolute expiry and before its idle deadline for the
  actor's roles as re-read under the lock (else 401
  `authentication_required`), and still holding ADMIN (else 403
  `forbidden`). The request was authorized from an earlier snapshot, and
  every concurrent change that could invalidate it — suspension, ADMIN
  removal, password change or reset — locks the same row `FOR UPDATE` and
  revokes the actor's sessions in that transaction, so it either committed
  first and is seen, or waits for the action. Roles are read by query after
  the lock. The transition then revokes sessions and
  reset proofs as above. Roles, consent and product participation are never
  touched.
- **Log.** After the commit, one line on `wolvstreet.identity_admin`:
  `identity.lifecycle action=… actor=<id> target=<id> from=… to=…`. Ids and
  states only, never an address. It is an application log, not a durable
  audit trail (D5).
- **Tests.** `tests/test_identity_admin.py` (SQLite: authorization, Origin
  guard, lookup, the state × action matrix, side effects, guards, the actor
  re-check, lock order, log line), the route probe in
  `tests/test_authorization_boundaries.py`, and
  `tests/test_postgres_identity_admin.py` (two admins on one target,
  suspension against login in both orders, the actor losing ADMIN, being
  suspended or having its password reset in flight, the actor's own login in
  flight, the target gaining ADMIN in flight, two admins acting on each
  other).
- **Console (G-3B, Issue #142).** `/admin/identities` in the ADMIN-gated
  admin console (`frontend/src/pages/admin/AdminIdentities.jsx`, rules in
  `frontend/src/components/admin/adminIdentity.js`, calls in
  `frontend/src/api/identityAdmin.js`). One exact-address lookup form, sent
  only in the POST body (never in a URL); no list, prefix search or
  suggestions. It shows name, email, status, roles, verification and the
  created/updated instants (UTC), nothing else. Suspend is offered for an
  ACTIVE identity and restore for a SUSPENDED one, never for the signed-in
  administrator or an identity holding ADMIN; these are affordances only,
  and the server decides. Each action is confirmed with its consequences and
  sent once (one request in flight at a time). A 409 reads the identity again
  at once and says why; a 404 clears the identity from the page, leaving no
  action; a lost answer (network failure, 5xx) is reported as
  an unknown outcome, nothing is sent or read again by itself, and no action
  is offered until a deliberate reload. 401 and 403 `forbidden` go to the
  console's access-loss handling. Tests: `frontend/tests/adminIdentities.test.mjs`
  and `frontend/e2e/adminIdentities.spec.js`.

## Maintenance entrypoint

`python -m app.scripts.maintenance` (`app/scripts/maintenance.py`, Issue #90
task A) runs the existing cleanup functions once, each under its own
contract and unchanged:

- **Parts.** Pending identities (`delete_expired_pending_identities`, D-17;
  it owns its per-identity transactions), sessions (`delete_stale_sessions`,
  D-38) and login throttles (`delete_stale_login_throttles`, D-41); the last
  two in one fresh session and transaction per batch, committed by the
  entrypoint. Each part repeats until its function returns 0, at most
  `MAINTENANCE_MAX_BATCHES` (100) times.
- **Status.** Each part reports `complete`, `incomplete` (the batch bound
  was reached, or pending identities eligible when the run started are
  still there) or `failed` (a database error; logged with its class only,
  and the other parts still run). Candidates for pending cleanup are taken
  oldest first, so an identity whose deletion keeps failing heads every pass
  and a pass can return 0 while eligible identities wait behind it: the
  entrypoint therefore re-reads the candidates after its passes instead of
  trusting a 0. The process exits 0 only when every part is `complete`.
- **Safety.** No network calls, no lock held across identities, no new
  schema; repeatable, and safe to run concurrently with the API, the
  security-email worker and another run (`SKIP LOCKED`). The entrypoint's
  own log lines carry counts and statuses only; the pending-cleanup service
  it calls still logs a failed deletion with the identity id and error class
  (`identity.pending_cleanup_failed`), unchanged.
- **Invocation.** Manual or by any external scheduler; nothing in the
  repository schedules it, and correctness never depends on when it runs.
- **Not included.** Purging consumed or expired verification tokens and
  terminal security-email intents: no bounded, contract-complete operation
  for them exists yet.
- **Tests.** `tests/test_maintenance.py`.

## Frontend lifecycle (IMPLEMENTED — Issue #98)

The browser side of this contract is implemented on the application host by
Issue #98 slices A, C, B and D0. [frontend/README.md](../frontend/README.md)
describes routes, states and error mapping. In summary:
- sign-in, `/auth/me` session restoration and sign-out;
- the D-18 return-intent module (`frontend/src/intent/returnIntent.js`);
- intent-gated registration with runtime consent discovery;
- check-email with user-triggered resend;
- verification with the token and the candidate password at `/auth/verify`,
  which creates no session.

- the Academy event-registration destination `/my-academy/register/:slug`
  (Issue #106 Slice D-b), which `academy.event.register` resumes to: the
  bridge for anonymous visitors, then a live re-read of the event, the
  participation policy and the caller's registrations, and registration only
  on an explicit acknowledgement of the exact discovered version (Academy
  spec §9.9). The public Register action is its intent-bearing entry, shown
  only while the backend reports registration open.

Account creation is available on its own and in context (FQ-20 reversed,
Issue #106; PR #125). The application host's Access screen pairs Sign in with
Create WOLVSTREET ID, and `/auth/register` creates a WOLVSTREET ID with or
without an `academy.event.register` intent; `POST /auth/register` was always
public, so no API changed. With an event intent the form keeps the event in
context, and only while that event can be registered for (F-1, PR #123).
Account creation, verification and sign-in never register anyone for an
event or grant any participation.

What it does not do:
- **Account creation is closed in production.** No Terms of Service or
  Privacy Policy version is configured there, so `GET /auth/registration-terms`
  answers 503 and the form is disabled with that reason. The versions are
  enabled only once the Terms/Privacy pages exist and verification email has
  passed end-to-end acceptance, so no one can create an ID that cannot be
  verified.
- **Registration is closed in production.** No participation-policy version
  is published there (the wording awaits legal review), so no event reports
  registration open and no Register action is shown. Development and test use
  the Academy draft mode (Academy spec §9.9.3).
- **A 202 is not delivery.** An accepted registration or resend proves
  nothing about delivery: see the email vendor adapter below.

## Remaining target lifecycle (ARCHITECTURE / TARGET — not implemented)

The target is defined by the
[Layer 1 architecture](WOLVSTREET_Layer1_Authentication_Identity_Architecture.md),
not here (§5.2, §6.1, §6.2, §6.8–§6.10). What the code still lacks:

- **A published Academy participation-policy version** (Academy OQ-4,
  spec §9.9.3). The destination and the acknowledgement are implemented
  (Issue #106, backend Slices A–C, frontend Slice D-b), but the wording is an
  unreviewed development draft (§9.9.9), so production publishes no version
  and registration stays closed.
- **A transactional email vendor adapter (D-22):** an implementation of
  `SecurityEmailProvider` for the selected vendor, mapping its responses to
  the four outcomes. Until it exists no verification email is sent outside
  development and test, so self-registered users cannot complete
  verification. The vendor is a procurement decision, deliberately
  deferred.

Exact provider, templates and throttle numbers are
implementation detail unless a decision constrains them (see
[WOLVSTREET_Phase2_Engineering_State.md](WOLVSTREET_Phase2_Engineering_State.md) §7.2).

## Deferred and separate

- **Password reset frontend (G-2B):** the `/auth/forgot` and `/auth/reset`
  pages are not built; the backend is (see "Password reset" below).
- **A "your password was changed" notification email:** D-22 mentions
  security notifications, but none is designed.
- **MFA, passkeys, OAuth/social login, magic-link and email-OTP login**:
  DEFERRED (architecture §12.1).
- **Email change** does not exist (DEFERRED). If added, it must withdraw
  outstanding tokens and re-verify the new address.
- **Token purge job** for consumed/expired `email_verification_token` and
  `password_reset_token` rows: not built (implementation detail of the
  target lifecycle).
- **Deactivation route, admin-on-admin lifecycle actions, a durable identity
  audit trail and step-up re-authentication**: not offered (Issue #140 D1,
  D2, D5, D7).
- **Administrator recovery** (Issue #140 D8, operational gap): if no
  administrator can act, nothing in the API or CLI restores an identity or
  promotes an existing one (`create_admin` refuses an existing address).
  Recovery is direct database access or a new administrator address.

## Authentication (Phase 03B)

Browser authentication is a server-side session referenced by the host-only
cookie `__Host-wolvstreet_session` (`Secure`, `HttpOnly`, `SameSite=Strict`,
`Path=/`, no `Domain`), established and consumed only on the application host
(`APP_ORIGIN`, D-40). There is no JWT, bearer token, `/auth/token` or CORS.
The full protocol, its deployment prerequisites and its tests are in the
[Phase 03B cutover record](WOLVSTREET_Layer1_Phase03B_Browser_Authentication_Cutover.md).

```
POST /api/v1/auth/login   {email, password} → 204 + Set-Cookie
                          401 invalid_credentials · 403 email_verification_required · 403 request_origin_rejected
                          429 login_throttled
POST /api/v1/auth/logout  → 204, cookie cleared (idempotent; revokes the presented session, valid or not)
GET  /api/v1/auth/me      → {id, email, full_name, status, roles}   (roles = ResolvedSession.roles)
                          401 authentication_required
POST /api/v1/auth/change-password  {current_password, new_password} → 204 + Set-Cookie (Phase 03C)
                          401 authentication_required (no valid session / changed meanwhile)
                          403 current_password_incorrect · 422 password_rejected (or the validation list)
                          429 password_change_throttled
POST /api/v1/auth/password-reset/request   {email} → 202 {} for every address (G-2A)
                          422 (validation list) · 403 request_origin_rejected
                          429 password_reset_request_throttled
POST /api/v1/auth/password-reset/complete  {token, new_password} → 204, cookie cleared, no session (G-2A)
                          400 password_reset_failed · 422 password_rejected (or the validation list)
                          403 request_origin_rejected · 429 password_reset_throttled
```

- **Request origin (D-44):** `app/core/request_security.py` refuses, before
  routing, any API request with `Sec-Fetch-Site: same-site/cross-site`, and
  any unsafe request whose `Origin` is not exactly `APP_ORIGIN` (missing and
  `null` included) or whose `Sec-Fetch-Site` is `none`. Login is covered
  (login CSRF). No CSRF token.
- **Login:** the attempt is counted and committed first
  (`app/services/login_throttle.py`, D-41: per client IP + normalised email
  and per client IP, keyed HMAC digests, fixed windows, never a permanent
  lockout; the client IP believes `X-Forwarded-For` only from
  `TRUSTED_PROXIES`). Then `verify_login` reads the identity, ends the read
  transaction and runs Argon2id with nothing open; `establish_session`
  re-checks the identity `FOR SHARE` and creates the session in one short
  transaction; the cookie is set only after that commit.
- **Failures:** unknown email, wrong password, unusable stored hash,
  SUSPENDED and DEACTIVATED all return the same `401 invalid_credentials`
  body, after the same single Argon2id computation. A correct password on
  a PENDING_VERIFICATION identity returns `403 email_verification_required`
  (D-45). No session is created in any of these cases.
- **Session use:** `current_session` (`app/core/deps.py`) resolves the cookie
  on the application host, renews at most every five minutes (committed
  before the handler, keeping the resolved snapshot) and returns
  `ResolvedSession`. Missing, malformed, unknown, revoked or expired sessions
  and inactive identities are `401 authentication_required`; no 401 clears
  the cookie.
- **Password change (Phase 03C, D-29):** see the
  [Phase 03C record](WOLVSTREET_Layer1_Phase03C_Password_Change.md). The
  current-password check is counted per identity and committed first
  (`record_password_change_attempt`, the D-41 pattern; default 5 per window);
  `prepare_password_change` verifies the current password and screens and
  hashes the new one with nothing open; `apply_password_change` locks the
  identity `FOR UPDATE`, re-checks it, stores the credential, revokes every
  session (`PASSWORD_CHANGE`) and creates exactly one new one; the cookie is
  set only after that commit. Identity state, roles, participation and email
  verification are untouched.
- Emails are matched case-insensitively (normalised to lower case).
- Every response under `/auth/`, and every response to a request carrying the
  session cookie, is `Cache-Control: no-store`.

## Browser error contract (Issue #94)

Every deliberate error answer is `{"detail": {"code": "<lower_snake_case>",
"message": "<text>"}}` (`app/core/api_errors.py`). A browser branches on the
HTTP status and `code`, never on `message`, which is display text and may
change. No code says whether an account exists or what state it is in: an
answer that must not distinguish its causes has one code and one
byte-identical body for all of them (`tests/test_browser_contract.py`).

| Status | Code | Answer |
|---|---|---|
| 400 | `verification_failed` | Every failed verification: unknown, expired, consumed or superseded token, wrong password, identity not pending |
| 400 | `password_reset_failed` | Every failed reset completion: malformed, unknown, expired, consumed or superseded token, a token of another purpose, identity no longer active |
| 401 | `invalid_credentials` | Every failed login: unknown address, wrong password, suspended, deactivated, identity changed during sign-in |
| 401 | `authentication_required` | No valid session (`current_session`), or the session ended during a password change |
| 403 | `email_verification_required` | Correct password, pending identity (D-45) |
| 403 | `current_password_incorrect` | Password change |
| 403 | `request_origin_rejected` | Origin / Fetch Metadata guard or not the application host (a deployment error, not a user error) |
| 403 | `forbidden` | Role check (`require_role`, `get_current_admin`, …) |
| 422 | `invalid_email`, `invalid_full_name`, `consent_version_mismatch`, `password_rejected` | Domain validation of the input only (`password_rejected` also on reset completion, for a usable token) |
| 429 | `registration_throttled`, `resend_verification_throttled`, `email_verification_throttled`, `login_throttled`, `password_change_throttled`, `password_reset_request_throttled`, `password_reset_throttled` | Always with `Retry-After` in seconds; a client waits, it does not retry automatically |
| 503 | `registration_unavailable` | `GET /auth/registration-terms` while a version is unpublished |
| 500 | `internal_error` | Any unhandled failure (`safe_server_errors`); nothing of the failure is returned |

Registration, resend and the password-reset request have no failure that
depends on the account: they answer 202 with the same body whatever the
address. Academy routes use the
same envelope with their own codes.

Two answers have another shape:

- **Request-schema validation** (422) keeps FastAPI's list (except where a
  route claims one specific error for a coded answer: an over-long token on
  password-reset completion is `400 password_reset_failed`),
  `{"detail": [{"type", "loc", "msg"}, …]}`, on every route. The
  `request_validation_error` handler drops `input` and `ctx`, so a
  submitted value (a password, for one) is never echoed back.
- **The host check** (`TrustedHostMiddleware`, when `TRUSTED_HOSTS` is set)
  answers a foreign `Host` with a plain-text 400. The frontend client
  (`frontend/src/api/client.js`) tolerates a body that is not JSON.

## Server-side sessions (Phase 03A, activated in 03B)

`app/services/auth_sessions.py` and `app/core/session_cookie.py` implement the
session layer of [the Layer 1 architecture](WOLVSTREET_Layer1_Authentication_Identity_Architecture.md)
§7.5–§7.6. They are the only browser authentication: login creates sessions,
`current_session` resolves and renews them, logout revokes them.

- **Token:** `secrets.token_urlsafe(32)` (256 bits, 43 base64url characters).
  `is_well_formed_session_token` accepts only that canonical form; anything
  else is refused before hashing or database access. Only the lowercase hex
  SHA-256 digest is stored. The raw token appears only in `IssuedSession.token`
  (excluded from `repr`) for the cookie helper.
- **Creation** (`create_session`, D-39): the caller verifies the password with
  no transaction open, then, in a short transaction, the identity is re-read
  `FOR SHARE` and the session is inserted only if it is still ACTIVE, verified
  and has the credential hash that was verified (`SessionNotCreated`
  otherwise). Absolute expiry = creation + 90 days, never extended.
- **Validity** (`resolve_session`): unrevoked, before absolute expiry, within
  the idle timeout of the identity's *current* roles (30 days; 12 hours with
  ADMIN) measured from `last_seen_at`, identity ACTIVE and verified — all read
  from the database on each call, in **one statement** (session, identity and
  roles joined), so one READ COMMITTED snapshot: a concurrent ADMIN change
  (roles + revocation, one transaction) is seen entirely or not at all. The
  result carries that snapshot's `roles`; authorization uses them, not a later
  reload of `user.roles`. Every failure returns None; database errors
  propagate.
- **Renewal** (`renew_session`, D-35/D-37): one conditional UPDATE, at most
  once per 5 minutes, never touching the revocation columns or the absolute
  expiry; a committed revocation makes it match nothing.
- **Revocation:** `revoke_session` (one, by id), `revoke_session_by_token`
  (logout: the session the cookie names, valid or expired) and
  `revoke_all_sessions` (bulk UPDATE) are terminal and keep the first time and
  reason. Reasons: LOGOUT, SIGN_OUT_ALL, PASSWORD_RESET, PASSWORD_CHANGE,
  SUSPENDED, DEACTIVATED, PRIVILEGE_CHANGE.
- **Serialization anchor** (`lock_identity`, D-36): password change,
  suspend, deactivate and ADMIN grant/removal lock the `UserAccount` row
  `FOR UPDATE` and revoke sessions in the same transaction (password reset
  will too when built), and so do registration restart and email
  verification (`apply_registration`, `apply_email_verification`).
- **Cleanup** (`delete_stale_sessions`, D-38): bounded batches (`SKIP LOCKED`)
  of sessions revoked, absolutely expired or idle-expired more than 30 days
  ago; the caller commits each batch. Run by the maintenance entrypoint
  (below); no scheduler yet; validity never depends on it.
  `delete_stale_login_throttles` does the same for ended throttle windows.
- **Cookie** (`set_session_cookie` / `clear_session_cookie`):
  `__Host-wolvstreet_session`, `Secure`, `HttpOnly`, `SameSite=Strict`,
  `Path=/`, no `Domain`, `Max-Age` up to the absolute expiry; set only by
  login and password change, cleared only by logout, never refreshed on
  renewal.

Race behaviour is tested against PostgreSQL in
`tests/test_postgres_auth_sessions.py` and `tests/test_postgres_auth_cutover.py`
(run in CI's PostgreSQL job).

## Password credentials (architecture D-08, D-21)

```
password ─► canonical (NFKC) ─► local policy ─► breached-password check ─► Argon2id hash ─► UserAccount.hashed_password
                                (policy.py)     (breach.py, fail-open)     (app/core/passwords.py)
```

- **Canonical representation:** a new password is converted once to Unicode
  NFKC (`canonical_password`). Length, contextual and blocklist checks, the
  breach lookup and Argon2id hashing/verification all use that exact form, so
  the password judged is the credential stored, and sign-in verifies the
  same form.

All password handling goes through `app/services/credentials/`
(`assess_new_password`, `set_password`, `hash_new_password`,
`store_new_password`, `verify_credential`, `stage_credential_upgrade`).
Registration, login, password change and password reset use these; none
touches hashes directly.

- **Policy** (`credentials/policy.py`, authoritative, local): 12–128
  characters of the canonical form (code points; never trimmed or truncated —
  a password whose canonical form exceeds 128 is refused).
  No composition rules; spaces, passphrases and any Unicode are allowed.
  Rejected: passwords built on WOLVSTREET/WOLVS, the email address or the
  person's name (allowing for case, spacing, symbols, digits and common
  substitutions such as `0`→`o`); entries of the bundled blocklist
  `credentials/common_passwords.txt` (also matched with surrounding
  digits/symbols removed); repeated characters or short repeated units; and
  keyboard/alphabet sequences. No periodic expiry.
- **Breached passwords** (`credentials/breach.py`): Pwned Passwords range API
  (k-anonymity, keyless). Only the first five hex characters of the SHA-1
  digest are sent, with `Add-Padding`; matching is local. Nothing about the
  password is logged. Any provider failure yields `UNAVAILABLE` and the
  password is judged on the local policy alone (fail-open).
  `BREACHED_PASSWORD_CHECK` = `hibp` (default) or `disabled` (tests).
- **Hashing** (`app/core/passwords.py`): Argon2id via `argon2-cffi`;
  baseline 19 MiB, 2 iterations, 1 lane, 16-byte salt, 32-byte hash, defined
  once in `ARGON2_PARAMETERS`. Hashing and verification use the canonical form.
  Parameters are recorded in each hash; raising them upgrades a hash on its
  next successful sign-in (`stage_credential_upgrade`, inside the session
  transaction and only while the stored hash is still the one verified). No
  pepper in v1. **Argon2id is the only scheme (D-42):** bcrypt support was
  removed without a migration path, since no real credentials existed; any
  other stored value (a bcrypt hash, the placeholder `x`) fails to verify
  without error.

## Authorisation primitives (`app/core/deps.py`)

| Dependency | Meaning | Failure |
|---|---|---|
| `current_session` | Valid session cookie on the application host, ACTIVE and verified identity; renews (D-35) | 401 |
| `get_current_user` / `require_authenticated_user` | The identity of `current_session` | 401 |
| `require_role(role)` | Authenticated and `ResolvedSession.roles` holds `role` | 401 / 403 |
| `require_any_role(*roles)` | Authenticated and `ResolvedSession.roles` holds at least one of `roles` | 401 / 403 |
| `get_current_admin` | Authenticated and `ResolvedSession.roles` holds ADMIN (every admin route) | 401 / 403 |

```python
@router.get("/mentoring")
def view(user: UserAccount = Depends(require_any_role(IdentityRole.MENTOR, IdentityRole.ADMIN))): ...
```

Product checks ("is this user a Lab member?") belong in the product's own
access module, layered after these dependencies (Academy:
`app/core/academy_access.py`; the Lab will add its own). Do not add `require_lab_user`-style
primitives to `deps.py`. See [authorization-boundaries.md](authorization-boundaries.md).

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
the `legaldocumenttype` enum. No trigger or function. Revision
`643cc0a017ba` adds `auth_session` (additive; no enum, trigger or function).
Revision `d27a193d68ca` adds `login_throttle` (Phase 03B; additive; no enum,
trigger or function). Revision `c4e7a19b2d63` adds `password_reset_token` and
lets `ck_security_email_intent_purpose` allow `PASSWORD_RESET` (G-2A; its
downgrade deletes reset intents first).

The earlier migration `a3f1c9e7b2d4` (which renamed the legacy `adminuser`
table to `useraccount` and introduced `userrole`) belonged to the retired
legacy lineage and survives in Git history only. Databases are provisioned
from empty; see [database-provisioning.md](database-provisioning.md).
