# WOLVSTREET — Layer 1 Authentication & Identity Architecture

> Status: **READY FOR IMPLEMENTATION** — Architecture Council review complete (decisions D-01 to D-22; session decisions D-29, D-35 to D-39; browser cutover decisions D-40 to D-46; transactional security email decisions D-47 to D-52; pending-registration credential binding decision D-53). Phase 03A session infrastructure (§7.5) activated by the Phase 03B browser authentication cutover (§7.6, [cutover record](WOLVSTREET_Layer1_Phase03B_Browser_Authentication_Cutover.md))
> Scope: Internal — Layer 1 only
> Last Updated: 2026-10-14
> Source of Truth: Yes — for the **target** Layer 1 authentication and identity architecture. Not for the current implementation, which [identity-and-authentication.md](identity-and-authentication.md) describes (§13.1)
> Maturity: Target architecture, **partly implemented**. The identity foundation, credentials, sessions, browser authentication, password change and password reset (backend G-2A, Issue #136; the `/auth/forgot` and `/auth/reset` pages G-2B, Issue #138) are implemented; ADMIN identity suspend and restore are implemented in the API (G-3A, Issue #140) and the console (G-3B, Issue #142); slice 1 of the pending-registration lifecycle is implemented (registration with consent and a request-level limit, restart with its verification-email abuse controls, the durable verification-email intent, and credential-bound verification with the D-20 consent guard; D-20, D-49, D-50, D-51, D-52.2, D-52.5, D-53); slice 2 implements the security-email worker, the provider abstraction and send-time token generation (D-51, D-52.1 to D-52.4; delivery protocol P-1 to P-15), but no vendor adapter exists (D-22, C-20), so no email is sent outside the tests; slice 3 implements verification-email resend (on the same abuse controls) and the D-48 bounded overlap, materialised at an issuance's first token-hash commit (D-48 to D-50, D-52, D-53); slice 4 implements D-17 pending cleanup, which removes an expired pending identity with its pending-phase consent (D-17, D-20 clarification, D-52.6); the browser contract surface is implemented (consent-version discovery, the `/auth/verify` link, stable error codes; Issue #94, no decision added); the frontend lifecycle on the application host is implemented (sign-in and session restoration, the D-18 return-intent module, intent-gated registration with consent discovery, check-email and resend, verification; Issue #98), and the D-18 Academy event-registration destination with end-to-end return-intent resumption (Issue #106 Slice D-b; registration stays closed in production while no Academy participation-policy version is published). §13.1 is the authoritative current-vs-target map; nothing in §3–§11 should be read as implemented unless §13.1 says so

**Derives from:** [WOLVSTREET_ARCHITECTURE.md](WOLVSTREET_ARCHITECTURE.md),
[Product Architecture v2 §48.1](WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md#481-public-surface-identity-and-the-portal).
**Related:** [identity-and-authentication.md](identity-and-authentication.md) (current implementation),
[identity-product-participant-boundary.md](identity-product-participant-boundary.md),
[authorization-boundaries.md](authorization-boundaries.md),
[WOLVS_Academy_Product_Specification.md](WOLVS_Academy_Product_Specification.md),
[Frontend Design & UX Specification](frontend/02-wolvstreet-frontend-design-and-ux-architecture-v1.md) (§13, §15–§16, FQ-01, FQ-21).

This document is the decision record for the Layer 1 authentication and
identity architecture. Decisions D-01 to D-12 came from the initial
architecture discussion. D-13 to D-22 came from the Architecture Council's
review of the Layer 1 Authentication Architecture Completion Audit. The
history is kept in §14.

It does not authorise implementation by itself. It creates no routes,
endpoints, schemas, migrations or dependencies. Implementation follows in
separately scoped tasks, after this document is reviewed and merged.

---

## How to read this document

| Marker | Meaning |
|---|---|
| **LOCKED** | An architecture decision. Changes only through a new, recorded decision (§14). |
| **IMPLEMENTATION DETAIL** | Deliberately left to implementation. Must satisfy the locked architecture; needs no Council discussion unless it exposes a genuine architectural conflict. |
| **DEFERRED** | Deliberately not part of Layer 1 authentication v1. Not to be designed now (§12.1). |
| **EXISTING CONFLICT** | Current repository behaviour or documentation that differs from the target and needs explicit migration or correction (§13). |
| **CURRENT** | Describes what exists in the repository today (§13.1). |

Numeric values that the Council locked (session lifetimes, pending-identity
cleanup, reset-link expiry) are stated as LOCKED. Other numeric parameters
(rate-limit thresholds, Argon2id costs, verification-link expiry) are
implementation details. *(Verification-link timing was later locked by D-49,
§6.8; the verification resend budget remains operational configuration under
D-50.)*

---

## 1. Scope

### 1.1 In scope

- The single Layer 1 WOLVSTREET identity, its profile boundary and its lifecycle.
- The browser frontend and API topology of the public and authenticated hosts.
- The public → authenticated transition and return intent.
- Registration, email verification, password policy and storage, login,
  password reset, password change and recovery.
- Browser sessions and their lifetimes, including operator (ADMIN) sessions.
- The minimum v1 authorization model and identity lifecycle operations.
- Identity-level legal consent.
- Transactional email as an architectural capability.

### 1.2 Out of scope

- **Layers 2, 3 and 4.** Desk, WOLVS Intelligence and any future financial
  infrastructure are not operational systems. Their identity and
  authentication architecture is **not** designed here and is not implied by
  anything here. Each will receive its own architecture when that system
  becomes operational.
- Environment-specific participation schemas (Academy, Lab, Floor, Mind).
  These belong to each environment's own product architecture.
- Infrastructure products: reverse proxy, cloud provider, hosting vendor,
  process topology, email vendor.
- Everything listed in §12.1.

### 1.3 Academy v2 constraint

Academy v2 is the current WOLVSTREET Academy model: **free**, primarily
online, sometimes physically hosted, education-oriented, and the public entry
gate into WOLVSTREET. Nothing in this architecture depends on, or introduces,
the retired Academy v1 model — paid programmes, paid course enrolment,
cohorts, cohort lifecycle, graduation or completion as the defining Academy
relationship. Authentication needs only that an environment's own records
refer to the identity (`user_id`).

---

## 2. Strategic Layer 1 context

### 2.1 Layers

```text
WOLVSTREET
├── Layer 1 — Participation             ← this document
│     ├── Academy — Learn
│     ├── Lab     — Develop
│     ├── Floor   — Practice
│     └── Mind    — Sustain
├── Layer 2 — Capital                   (future)
│     └── Desk
├── Layer 3 — Intelligence              (future)
│     └── WOLVS Intelligence
└── Layer 4 — Financial Infrastructure  (future)
      └── Future WOLVSTREET Network / programmable financial infrastructure / related systems
```

The layer naming above follows the architecture discussion. Existing
foundational documents name Layer 1 and Layer 4 differently (§13, C-01, C-02).

### 2.2 Terminology

| Term | Meaning in this document |
|---|---|
| **Identity** | The person's Layer 1 WOLVSTREET account and authentication relationship: authentication identifier, credential, lifecycle state, verification state, security metadata (§4). |
| **Profile** | Information about the person that is not required to establish or authenticate the account. In v1: `full_name` (§4). |
| **Identity state** | The lifecycle state of an identity (§5). Answers *can this identity authenticate?* |
| **Participation** | A relationship between an identity and a Layer 1 environment (Academy participant, Lab member, Floor participant, Mind participant), owned by that environment. |
| **Authorization** | The rules deciding which actions an authenticated identity may perform (§8). |
| **Authentication method** | A means of proving control of an identity (in v1: password). A capability attached to the identity, not an identity of its own. |
| **Operator** | A WOLVSTREET staff member holding a global operator role (STAFF, MENTOR, ADMIN). |
| **Session** | Server-managed state representing an authenticated browser, referenced by a cookie (§7). |
| **Idle timeout** | Rolling inactivity limit of a session. |
| **Absolute lifetime** | Maximum age of a session regardless of activity. |
| **Return intent** | A typed, known destination or action carried through authentication (§10). |
| **Public host** | `www.wolvstreet.com`. |
| **Layer 1 application** | `app.wolvstreet.com`. |

---

## 3. Locked architecture

### 3.1 Principles (LOCKED)

1. **One person → one Layer 1 WOLVSTREET identity → multiple environment
   relationships** (D-01). There is no Academy, Lab, Floor or Mind account.
   Contextual access does not imply contextual identity.
2. **WOLVSTREET owns the identity.** Authentication methods are capabilities
   attached to it; adding one never creates a second identity (D-09).
3. **Identity state, participation and authorization are independent**
   (D-12, D-19):

   ```text
   ┌────────────────────┬────────────────────────────────────────────┐
   │ IDENTITY STATE     │ Can this identity authenticate?            │
   ├────────────────────┼────────────────────────────────────────────┤
   │ PARTICIPATION      │ Which WOLVSTREET environments is this      │
   │                    │ person part of?  (owned by each domain)    │
   ├────────────────────┼────────────────────────────────────────────┤
   │ AUTHORIZATION      │ What actions may this person perform?      │
   └────────────────────┴────────────────────────────────────────────┘
   ```

   Environment participation is never encoded in identity state
   (`ACADEMY_ACTIVE`, `LAB_ACTIVE`, … are prohibited). An `ACTIVE` identity
   with no environment relationships is a valid authenticated participant.
4. **Email ownership is authoritative** (D-17). Proving control of the
   mailbox is what establishes control of the identity.
5. **Minimalism.** Collect only what identity requires; introduce
   infrastructure only for a concrete requirement; prefer simple primitives
   that can evolve.

### 3.2 Topology (LOCKED — D-02, D-03, D-14)

```text
 www.wolvstreet.com                         app.wolvstreet.com
 public institutional experience            authenticated Layer 1 application
 (public build)                             (authenticated build; includes /admin)
        │                                           │
        │  /api/*  (same origin)                    │  /api/*  (same origin)
        └──────────────────┐     ┌──────────────────┘
                           ▼     ▼
                     FastAPI (Layer 1 backend)
                               │
                               ▼
                          PostgreSQL
```

- Both hosts route `/api/*` on their own origin to the Layer 1 backend.
- The browser-facing API base is the relative path **`/api/v1`**.
- The browser does not depend on a cross-origin `api.wolvstreet.com` for
  Layer 1 authentication. `api.wolvstreet.com` remains a possible future
  boundary for external clients (§12.1).
- **Browser CORS is not part of the Layer 1 authentication architecture.**
- One frontend repository/codebase may produce separate public and
  authenticated builds/deployment targets that share the WOLVSTREET design
  system and components.
- No per-environment hosts (`academy.`, `lab.`, `floor.`, `mind.`) exist for
  Layer 1 authentication.
- The session cookie exists only on `app.wolvstreet.com` (§7). The public host
  never holds or receives it.
- **IMPLEMENTATION DETAIL:** reverse proxy, hosting, process topology and the
  exact build/deployment configuration. This document locks none of them.

### 3.3 Decision summary

| Area | Locked decision | Ref |
|---|---|---|
| Identity | One unified Layer 1 identity | D-01 |
| Identity / Profile | Conceptual separation; `full_name` is profile; one table acceptable in v1 | D-13 |
| Hosts | `www` public, `app` authenticated, `app/admin` for operators | D-02, D-14, D-15 |
| API | Same-origin `/api/*` on both hosts; relative `/api/v1`; no browser CORS | D-03, D-14 |
| Sessions | Server-managed cookie sessions; no browser-stored JWTs | D-04 |
| Session lifetime | Normal: 30-day idle + 90-day absolute. ADMIN: 12-hour idle + 90-day absolute | D-05, D-15, D-16 |
| Registration | Full name, email, password, Terms and Privacy acceptance | D-06, D-20 |
| Verification | Single-use hashed link; token in URL fragment; no session on verification; activating a pending identity also requires proof of its current candidate credential | D-07, D-18, D-53 |
| Passwords | 12–128 characters, no composition rules, Argon2id; local blocklist + k-anonymity breach check | D-08, D-21 |
| Login | Verified email + password | D-09 |
| Recovery | One-time reset link (~1 hour); revokes all sessions; no automatic login | D-10 |
| Lifecycle | `PENDING_VERIFICATION`, `ACTIVE`, `SUSPENDED`, `DEACTIVATED`; ADMIN-only lifecycle operations | D-11, D-17, D-19 |
| Authorization | Global operator roles STAFF, MENTOR, ADMIN; `MEMBER` retired; environment authority in domain records | D-12, D-15, D-19 |
| Legal consent | Append-only record of accepted Terms and Privacy versions | D-20 |
| Email | Replaceable transactional email abstraction under `wolvstreet.com` | D-22 |

---

## 4. Identity / Profile boundary (LOCKED — D-13, D-06)

```text
Identity                                   Profile
├── authentication identifier (email)      ├── full_name
├── credential (password hash)             └── future person-facing information
├── lifecycle state
├── verification state
└── authentication / security metadata
```

- **Identity** is the person's Layer 1 WOLVSTREET account and authentication
  relationship.
- **Profile** is information about the person that is not inherently required
  to establish or authenticate the account.
- `full_name` is **profile** information, not an authentication credential or
  identifier. It is still required at registration (D-06).
- This is a **conceptual** boundary. It does not require separate tables in
  v1; keeping `full_name` on the existing identity/account record is
  acceptable. Whether and when to separate them physically is an
  implementation detail.
- Participation data is neither identity nor profile. It lives in each
  environment's own records (§8.3).

### 4.1 Registration fields (LOCKED — D-06, D-20)

| Field | Required | Belongs to |
|---|---|---|
| Email address | Yes | Identity |
| Password | Yes | Identity (stored only as an Argon2id hash) |
| Full name | Yes | Profile |
| Accepted Terms of Service version | Yes | Legal consent (§9) |
| Accepted Privacy Policy version | Yes | Legal consent (§9) |

**Not collected at registration:** phone number, username, date of birth,
address, country, profile photo, trading experience, or any other profile
information. Identity creation is minimal; information is not collected
because it might become useful someday. Phone and username are DEFERRED
(§12.1).

---

## 5. Identity lifecycle (LOCKED — D-11, D-17, D-19)

### 5.1 States and transitions

```text
PENDING_VERIFICATION ──(cleanup after 7 days unverified)──► removed
        │
        │ email ownership verified
        ▼
      ACTIVE ◄─────────────┐
      /    \               │
     /      \              │ RESTORE (ADMIN)
    ▼        ▼             │
SUSPENDED  DEACTIVATED     │
 (ADMIN)    (ADMIN)        │
    │                      │
    └──────────────────────┘
```

Only the transitions drawn are part of the architecture. Others (for example
`SUSPENDED → DEACTIVATED`, or leaving `DEACTIVATED`) are not defined in v1;
adding one requires a new decision.

### 5.2 `PENDING_VERIFICATION`

The identity exists; email ownership has not been proven.

- No normal authenticated Layer 1 application session can be obtained.
- Only controlled verification-related flows are available. Verification
  resend is rate-limited.
- Successful verification transitions the identity to `ACTIVE`. It does
  **not** create a session (D-18).
- Password reset is not part of the pending flow in v1.
- Pending identities that remain unverified for **7 days** are eligible for
  cleanup (D-17).

**Registration ownership (D-17).** Email ownership is authoritative. An
unverified registration attempt must never acquire durable control over an
identity merely because it was created first.

- There is **one** pending identity per email address, never several
  competing ones.
- Registration responses stay generic and never reveal whether an identity
  exists.
- A pending registration may be restarted or recovered through the
  email-ownership verification flow.
- An unverified registration cannot permanently control the identity. Once
  email ownership is proven, the legitimate owner must be able to establish or
  re-establish the credential used for normal authentication.
- Outstanding verification tokens are invalidated when the pending
  registration flow is restarted or replaced, as appropriate.
- **Prohibited:** any rule such as "every new registration automatically
  overwrites the pending identity's password". That rule is takeover-prone.
- **IMPLEMENTATION DETAIL:** the exact mechanism for safely restarting a
  pending registration, provided it satisfies the principle above.

*(Clarified by D-53, §6.10: a pending identity holds exactly one **candidate
credential**. An accepted registration restart may replace it, because
activation requires both a valid verification token and proof of the current
candidate credential; a replaced credential can never become authoritative
through a mailbox click alone, which is the takeover the prohibition above
guards against. Restart does not reset the 7-day cleanup deadline.)*

*(Clarified by Architecture Council ratification, 2026-10-08 — no new
decision: when D-17 cleanup removes an abandoned, never-activated
`PENDING_VERIFICATION` identity, its legal-consent records (§9, D-20) are
deleted in the same transaction, under the `UserAccount` serialization lock,
before the identity is deleted. Consent recorded before email ownership was
proven belongs to no proven subject. This is not a general consent-retention
policy: the consent of identities that are or were `ACTIVE`, `SUSPENDED` or
`DEACTIVATED` is unaffected, and its retention remains deferred (§12.1).)*

### 5.3 `ACTIVE`

Email ownership is proven; the identity may authenticate.

- `ACTIVE` implies **no** Academy, Lab, Floor or Mind participation.
- An `ACTIVE` identity with no environment relationships and no role is valid.

### 5.4 `SUSPENDED`

A temporary operational or security restriction, applied by an ADMIN.

- All existing sessions are revoked; new authentication is blocked.
- The identity remains intact; participation relationships remain unless
  separately changed.
- An ADMIN may restore the identity to `ACTIVE`.

### 5.5 `DEACTIVATED`

The identity is closed and cannot authenticate. Applied by an ADMIN.

- All existing sessions are revoked.
- Deactivation is **not** deletion. Deletion, archival, anonymization and
  retention are DEFERRED (§12.1).
- Users cannot self-deactivate in v1 (D-19).
- The current `DISABLED` status maps conceptually to `DEACTIVATED` (D-19,
  §13, C-07).

### 5.6 Lifecycle operations

| Operation | Transition | Who | Effect on sessions |
|---|---|---|---|
| Verify email | `PENDING_VERIFICATION → ACTIVE` | Mailbox owner who also proves the current candidate credential (D-53) | None created |
| Suspend | `ACTIVE → SUSPENDED` | ADMIN only | All revoked |
| Restore | `SUSPENDED → ACTIVE` | ADMIN only | None (user signs in again) |
| Deactivate | `ACTIVE → DEACTIVATED` | ADMIN only | All revoked |
| Cleanup | Unverified pending identity removed after 7 days | System | — |

---

## 6. Authentication

### 6.1 Registration (LOCKED — D-06, D-17, D-20)

```text
register (email, password, full name, Terms + Privacy acceptance)
  → validate input and password policy (§6.3)
  → create or restart the single PENDING_VERIFICATION identity (§5.2)
  → record legal consent (§9)
  → send verification email (§6.7)
  → generic response
```

*(Refined by D-52.1, §6.9: "send verification email" means committing a
durable verification-email intent. Restart semantics refined by D-53, §6.10.)*

### 6.2 Email verification (LOCKED — D-07, D-18)

- Mechanism: **email verification link**. Email OTP is not used for initial
  verification.
- Tokens are cryptographically random, single-use, time-limited, and stored
  server-side only as hashes.
- **No state-changing GET.** The preferred browser flow carries the token in
  the URL fragment, `app.wolvstreet.com/auth/verify#token=…`; the frontend
  extracts it and submits it to the backend. The token is therefore never in
  the initial HTTP request URL.
- Verification does **not** create a session. Target flow:

  ```text
  PENDING_VERIFICATION → email ownership verification → ACTIVE
                       → explicit login → authenticated session
  ```

- Resend is controlled and rate-limited; expiry and error states are clear.
- **IMPLEMENTATION DETAIL:** the exact verification-link expiry (the current
  mechanism uses 24 hours, §13.1). *(Settled by D-49, §6.8: 30-minute token
  lifetime, 60-second resend cooldown, 10-minute previous-token overlap.)*

*(Refined by D-53, §6.10: for a `PENDING_VERIFICATION` identity, the token
proves control of the email channel but is not sufficient on its own;
activation also requires proof of the identity's current candidate
credential. Verification remains link-based and still creates no session.)*

*(Browser contract, Issue #94 — no decision added; aligns the implementation
with the link above. The link is `APP_ORIGIN/auth/verify#token=…`: a
**frontend route** on the application host, never an API endpoint and never
a state-changing GET. The page reads the token from the fragment, removes it
from the address bar (`history.replaceState`) before anything else loads,
keeps it in memory only, loads no third-party resources, and submits it with
the candidate password to `POST /api/v1/auth/verify-email`. Every failure is
one generic answer, `400 verification_failed`. The link carries no return
intent (§10). `APP_ORIGIN/auth/reset#token=…` is **reserved** for completing
a D-10 password reset, with the same handling; reset itself is not designed
here. `/auth/*` on the application host is the frontend namespace for
unauthenticated Layer 1 pages, distinct from the API's `/api/v1/auth/*`.)*

### 6.3 Password policy and storage (LOCKED — D-08, D-21)

| Rule | Value |
|---|---|
| Length | 12–128 characters |
| Composition rules | None |
| Spaces / passphrases | Allowed |
| Silent truncation | Never |
| Periodic expiry | None |
| Password managers and browser autofill | Must work |
| Storage | Argon2id; never plaintext, reversible or otherwise recoverable |
| Pepper | Not required initially |

Weak and breached passwords (D-21):

1. A **local common/weak-password blocklist**.
2. **HIBP-style k-anonymity breached-password checking.** The external service
   receives only the minimum information required for the k-anonymity lookup.
3. If the external service is unavailable, registration **continues** using
   the local policy and blocklist. External availability is never a hard
   dependency for registration.
4. Obvious contextual passwords are rejected: those built on "WOLVSTREET", the
   email address, the full name, or obvious variants.

**IMPLEMENTATION DETAIL:** the exact local list, the lookup mechanism, and the
Argon2id parameters (set after benchmarking the deployment host, and recorded
in the self-describing hash so they can be raised later).

### 6.4 Login (LOCKED — D-09, D-17)

| Aspect | Decision |
|---|---|
| Identifier | Verified email address |
| Authenticator | Password |
| Precondition | Identity is `ACTIVE` |
| Result | New server-managed session (§7) |
| Pending identity, correct password | Controlled "verify your email" flow; no session |
| Incorrect credentials, unknown email, suspended, deactivated | Generic failure |
| Social / federated, magic-link, email-OTP, username login | Not in v1 (§12.1) |

Failed attempts are rate-limited and progressively throttled. CAPTCHA only
when abuse evidence warrants it.

### 6.5 Password reset and recovery (LOCKED — D-10)

```text
request reset → generic response → reset email only if an ACTIVE identity exists
  → reset link (one-time, ~1 hour, hashed, single-use, rate-limited)
  → set new password (policy §6.3)
  → revoke ALL sessions
  → fresh login required (no automatic authentication)
```

- Reset never changes identity state; it does not reactivate a suspended or
  deactivated identity.
- Email ownership is the primary recovery mechanism in v1. If a user has lost
  access to their email, controlled manual support recovery is required; its
  operational policy is not part of this architecture. No alternate automatic
  recovery channel exists.

### 6.6 Password change (LOCKED — D-10, refined by D-29)

```text
authenticated user → verify current password → set new password (policy §6.3)
  → revoke ALL existing sessions (the current one included)
  → create ONE new session for the browser that made the change
```

The old session and its token are not preserved (D-29, stronger than D-10's
"preserve the current session"). Revocation and the new session are one
transaction on the serialization anchor (§7.5).

### 6.7 Transactional email (LOCKED — D-22)

WOLVSTREET requires a **transactional email delivery abstraction** for
authentication flows: email verification, password reset, and relevant
security/account notifications.

- Delivered through a transactional provider/API.
- Sender domain under `wolvstreet.com`, with SPF, DKIM and DMARC.
- A provider failure must not expose sensitive token material (tokens are
  never logged, returned or stored in plaintext).
- The provider can be replaced without redesigning authentication.
- **Not an architecture decision:** the concrete vendor. Provider selection is
  an implementation, deployment and procurement decision.
- **IMPLEMENTATION DETAIL:** the adapter, templates, send timing and
  bounce/failure handling. *(Send timing and failure semantics refined by
  D-51, §6.8; token custody and delivery semantics by D-52, §6.9. Inbound
  bounce, complaint and delivery callbacks are DEFERRED by D-52.7.)*

### 6.8 Transactional security email (LOCKED — D-47 to D-51)

These decisions refine D-22 (§6.7) and the verification flow of D-07, D-17
and D-18 (§5.2, §6.2). The abstraction, sender domain and token-secrecy
requirements of §6.7 are unchanged.

**Identity security subsystem (D-47).** Transactional security email is part
of the identity security subsystem, not a general notification feature.
Verification, password-reset and other security-sensitive emails belong to the
identity/security architecture and follow its security, lifecycle,
abuse-control and observability requirements (§11).

**Verification token overlap (D-48).** Verification tokens use **bounded
overlap** semantics. When a newer verification token is issued:

- the newest token is preferred;
- a recently issued previous token may remain valid for a bounded overlap
  period, so that delayed email delivery does not trap a legitimate user;
- the overlap is always bounded and never creates indefinite validity.

The single-use, hashed and time-limited requirements of §6.2 still apply to
every token, including one inside the overlap period.

**Verification timing (D-49).** The initial Layer 1 v1 policy:

| Parameter | Value |
|---|---|
| Verification token lifetime | 30 minutes |
| Resend cooldown | 60 seconds |
| Previous-token validity overlap | 10 minutes |

The resend budget is not part of D-49; it is governed by D-50.

**Resend abuse control (D-50).** Verification-email resends are protected by
bounded, layered controls at both the pending-identity level and the
client/network/infrastructure level. The controls must:

- limit repeated verification-email generation for a pending identity with a
  **rolling budget**;
- retain the 60-second resend cooldown (D-49);
- protect the endpoint against request, client and network abuse
  independently of the identity-level email budget;
- protect transactional email-provider capacity and sender/domain reputation;
- apply temporary retry restrictions, never a permanent lock of the identity;
- preserve anti-enumeration behaviour through generic external responses;
- recover automatically as rate-limit windows expire;
- remain compatible with the pending-identity cleanup policy (D-17, §5.2).

**Not an architecture invariant:** the resend budget value. It is operational
configuration. The starting point discussed by the Council — 5 successful
verification-email sends per pending identity per rolling hour — is an initial
operational setting, not a locked number.

*(Clarified by D-52.5, §6.9: the per-identity budget counts **committed
verification-email intents**, not "successful sends". It never counts
provider acceptance or mailbox delivery. The initial operational setting is
therefore 5 committed verification-email intents per pending identity per
rolling hour; the value itself is unchanged and remains configuration.)*

**Failure and delivery semantics (D-51).** Security-email delivery is
asynchronous to identity-state transactions and uses a **durable
PostgreSQL-backed outbox**.

```text
one database transaction:
  identity state + security artifact (e.g. token hash) + email-delivery intent
  → commit
background worker:
  outbox intent → provider abstraction (D-22) → sent | retry | failed
```

- Identity state, security artifacts and the corresponding email-delivery
  intent are committed **atomically** in the same transaction. Once that
  transaction commits, email-provider availability never rolls back or
  invalidates the identity state.

  *(Clarified by D-52.1, §6.9: for security emails, the originating
  transaction commits **identity state + the durable security-email intent**.
  The security token and its hash are created when the asynchronous worker
  processes the intent, not in the originating transaction. The D-51
  guarantee is unchanged: identity state and the durable email intent are
  committed atomically; provider delivery is asynchronous and cannot roll
  back identity state.)*
- Delivery is performed by a background worker, through the transactional
  email provider abstraction of D-22.
- The worker distinguishes failure classes:

  | Class | Examples | Handling |
  |---|---|---|
  | Transient | Provider timeout, connection failure, provider 5xx, temporary provider throttling/rate limiting, similar temporary conditions | Retried with bounded backoff |
  | Permanent | Invalid recipient, invalid provider configuration, permanent provider rejection, similar non-recoverable conditions | Not retried indefinitely |

- Internal delivery semantics are **at-least-once**, not exactly-once. Where
  the selected provider supports idempotency, the provider abstraction may use
  it to reduce duplicate delivery. Exactly-once delivery of external email is
  never claimed.
- Provider-specific errors and details are internal observability information
  and are never exposed through normal API responses.
- **Not required for Layer 1 v1:** Kafka, RabbitMQ, Redis Streams or any other
  distributed messaging platform; multi-provider active/active delivery;
  automatic multi-provider failover. A PostgreSQL-backed outbox plus a
  deliberately simple worker is the intended v1 direction.
- **IMPLEMENTATION DETAIL:** outbox schema, worker scheduling, backoff
  parameters, retry limits, and the provider-error-to-class mapping, within
  the rules above.

*(Intent validity, token custody across retries, delivery-outcome meaning,
terminal intent states and durable outbox state are refined by D-52, §6.9.)*

### 6.9 Security email intent and token custody (LOCKED — D-52)

D-52 refines D-50 and D-51 (§6.8). It settles when security-email tokens
exist, when a durable intent may still produce an email, and what WOLVSTREET
may know and persist about delivery. It applies to **email verification** and
**password-reset** emails. It gives both a common send-time generation and
secret-custody architecture; it does **not** unify their token-lifecycle
policies.

**Token generation timing (D-52.1).** Security-email tokens are generated at
asynchronous send time, not during the originating identity transaction.

```text
originating transaction:
  identity state + durable security-email intent → commit
worker, per intent:
  1. verify the intent is still valid (D-52.2)
  2. generate the security token
  3. store only the token hash
  4. send the plaintext token through the provider abstraction (D-22)
```

- Plaintext token material is never persisted.
- The token lifetime begins when the token is generated for delivery.
- This does not require a particular worker implementation.

**Intent validity at send time (D-52.2).** A security-email intent may produce
an email only if, at send time and within the appropriate identity
serialization transaction (§7.5):

1. the identity still exists;
2. the identity is in the state required for that purpose — verification
   requires `PENDING_VERIFICATION`; password reset requires `ACTIVE`;
3. the intent has not been cancelled;
4. the intent's send deadline has not expired.

Any event that invalidates outstanding security tokens for a purpose also
cancels the corresponding unsent security-email intents **in the same
transaction**. These events include successful email verification,
pending-registration restart (D-17), successful password reset, authenticated
password change, suspension, deactivation, and pending-identity cleanup or
removal.

- The send-time check is operational hygiene, **not** the security boundary.
  The security boundary remains token consumption, where the token must be
  valid, single-use, unexpired, associated with the correct purpose and
  identity, and compatible with the current identity state (§6.2, §6.5).
- At most one unsent intent exists per `(identity, purpose)`. Repeated
  requests while an eligible unsent intent exists may merge into it rather
  than create additional queued work.
- Each intent has a bounded send deadline, established when the intent is
  created.
- The recipient address is resolved from the authoritative identity at send
  time, not copied into the outbox. Email-address change is outside the v1
  identity model (§12.1).
- Generation or version counters are **not** an architecture requirement.

**Token lifecycle across retries (D-52.3).**

- Each provider attempt may generate a fresh token.
- The token hash is committed before the corresponding plaintext token leaves
  the application process.
- All tokens generated while processing the same intent form **one
  issuance**. Retries of the same intent do not cause token supersession.
- D-48 supersession and overlap apply between separate verification
  issuances, not between retries of the same intent:

  ```text
  Token A → provider attempt ambiguous → retry → Token B
  ```

  Token A does not become invalid merely because Token B was generated. The
  existing bounded-overlap and token-consumption rules govern the result.
- The issuance stays bounded through retry limits, token expiry and the
  intent send deadline.
- D-48's overlap policy is **not** extended to password-reset tokens.
  Password-reset token lifetime and semantics remain governed by D-10 (§6.5)
  until a future explicit decision changes them.

**Delivery outcome semantics (D-52.4).** For Layer 1 v1, **"sent" means the
transactional email provider accepted the email submission.** This is the
strongest delivery fact WOLVSTREET can reliably observe without inbound
delivery callbacks.

- WOLVSTREET never claims that an email was delivered to a mailbox, received,
  opened or read.
- Delivery outcome never changes identity state or authentication state,
  never validates or invalidates an identity independently, and is never an
  authority over account status.
- Delivery state is not exposed through normal user-facing authentication
  responses, which stay generic where anti-enumeration requires it (§11.1
  item 7).
- Coarse delivery state may be available internally for support and
  operations. Tokens, email bodies and raw provider responses are never
  exposed.
- Terminal intent states:

  | State | Meaning |
  |---|---|
  | `SENT` | The provider accepted the submission |
  | `FAILED` | Permanent failure, or retries exhausted (D-51) |
  | `CANCELLED` | The intent became invalid before sending (D-52.2) |

  Retry is an in-progress condition, not a terminal state. A cancelled intent
  is not a delivery failure.

**Verification email abuse-budget semantics (D-52.5).** The
per-pending-identity verification-email rolling budget (D-50) is consumed when
a **verification-email intent is committed**, including the intents created by
initial registration and by registration restart.

- A repeated request that merges into an existing eligible unsent intent does
  not consume another budget unit.
- Worker retries do not consume additional budget.
- Provider failures and ambiguous provider outcomes do not refund budget.
- The budget never counts provider acceptance or mailbox delivery.
- Client/network/infrastructure rate limits remain separate and operate at the
  request level.
- **Not an architecture invariant:** the numeric budget. It remains
  operational configuration (D-50).

**Durable state vs security observability (D-52.6).** Durable security-email
state contains only what is needed to identify the intent, the identity and
the purpose; track lifecycle state; schedule and retry work; enforce validity
and deadline rules; and record terminal failure classification:

- intent identity, identity reference, purpose and lifecycle state;
- creation timing and send deadline;
- retry/attempt and next-attempt scheduling information;
- coarse terminal failure classification.

Rules:

- Per-attempt diagnostics belong in structured, secret-free security and
  operational logs, not in a mandatory per-attempt history table.
- Never persisted or logged: plaintext security tokens, token-bearing URLs,
  rendered email bodies, raw provider responses, or unnecessary recipient
  email addresses.
- The recipient address is resolved from the authoritative identity, not
  copied into the durable outbox.
- When an identity is removed, its unsent security-email intents do not
  survive as orphaned security work.
- No general notification analytics system.
- **IMPLEMENTATION DETAIL:** exact columns and schema; whether and where
  provider message IDs are retained or logged.

**Provider callbacks, bounces and complaints (D-52.7 — DEFERRED).** Not
required for Layer 1 v1 authentication correctness, and not built in v1:

- provider delivery webhooks and provider callback endpoints;
- bounce and complaint callbacks;
- WOLVSTREET-side suppression lists;
- mailbox-delivery tracking;
- open/click tracking.

Provider dashboards may be used operationally where available. These may be
revisited if sender reputation, support volume or operational requirements
justify them.

**Not part of D-52:** Kafka, RabbitMQ, Redis Streams or any event bus; a
generic notification platform; multi-provider active/active or failover; email
analytics; bounce-processing or suppression-list infrastructure; mandatory
generation or version counters; per-attempt database history; token encryption
or key-management architecture; a password-reset overlap policy.

**Operational configuration:** the send-deadline duration, retry limits and
backoff (D-51), and the verification resend budget (D-50).

### 6.10 Pending-registration credential binding (LOCKED — D-53)

D-53 refines how D-17 (§5.2) and the verification flow of D-07 and D-18
(§6.2) apply to the pending-registration lifecycle. It does not replace or
reopen them.

**Core invariant.** A `PENDING_VERIFICATION` identity has exactly one
**candidate credential**. An accepted registration restart may replace it,
but only while the identity remains `PENDING_VERIFICATION`. Replacing it
invalidates every previous verification proof and results in a new
verification-email intent. Activation requires **both**:

1. a valid, unconsumed, unexpired verification token, proving control of the
   registered email channel; and
2. proof of the identity's **current** candidate credential.

A verification token alone can never activate a pending identity.

**Security rationale.** D-53 prevents pre-account takeover. A verification
email proves control of the email channel; the password submitted with an
unverified registration is only a candidate until activation. If token-only
activation were allowed, a malicious party could:

1. register someone else's email address with an attacker-chosen password;
2. cause a verification email to reach the legitimate mailbox owner;
3. rely on the owner clicking the verification link;
4. obtain an `ACTIVE` identity whose password the attacker controls.

Requiring email-channel proof **and** current-candidate-credential proof
closes this. It is also why a restart may safely replace the candidate
credential: causing a new verification email to be sent never lets anyone
activate the identity without knowing the credential now bound to it.

**Candidate credential.** While an identity is `PENDING_VERIFICATION`:

- it has exactly one candidate credential, held as the normal password hash on
  the pending identity;
- the candidate credential is not a separate account or identity (D-01);
- it is never stored in a verification-email intent, a verification token or
  any email-delivery state (D-52);
- plaintext passwords are never persisted; Argon2id remains the only hashing
  scheme, and the password policy of §6.3 applies unchanged;
- authenticated password change (D-29, §6.6) does not apply, because a
  pending identity is not authenticated (D-45).

On activation the candidate credential becomes the identity's normal account
credential. There is no separate "pending password" system after activation.

**Registration restart.** A registration attempt against an existing
`PENDING_VERIFICATION` identity may be treated as a registration restart. An
accepted restart, atomically:

1. replaces the pending identity's candidate credential;
2. invalidates outstanding verification proofs for that identity;
3. cancels unsent verification-email intents of the superseded verification
   state (D-52.2);
4. commits the new verification-email intent;
5. leaves the identity `PENDING_VERIFICATION`.

These succeed together or not at all. The restart must pass the applicable
verification-email abuse controls (D-49 cooldown, D-50 budget as clarified by
D-52.5, request-level limits). If any of them refuses the restart, no
credential or verification state changes, no intent is committed, and the
external response stays generic (§11.1 item 7). A registration attempt
against an identity that is not `PENDING_VERIFICATION` is not a restart and
changes no credential.

**Restart does not extend pending lifetime.** A restart does **not** reset the
original pending-identity cleanup deadline (7 days, D-17). The pending
lifetime stays bounded, and restarts cannot keep an abandoned pending identity
alive indefinitely. D-53 introduces no cleanup-extension mechanism.

**Verification is a two-proof operation.**

```text
valid verification token  +  current candidate credential
                          ↓
                PENDING_VERIFICATION → ACTIVE
```

A valid token without the correct current candidate credential does not
activate the identity; a correct candidate credential without a valid token
does not either. Credential-proof verification follows the established
protection pattern (D-39, D-41):

- applicable attempt throttling is committed independently;
- the expensive password verification runs outside the identity
  serialization transaction, never while holding the identity lock;
- the final transition runs under the identity serialization anchor (D-36),
  re-checking that the identity is still `PENDING_VERIFICATION` and that its
  candidate credential is unchanged;
- token consumption and activation commit atomically, together with the
  D-52.2 invalidation of the identity's other outstanding verification
  tokens and cancellation of unsent verification intents.

**Proofs do not cross a credential replacement.** D-48 overlap applies only
between verification issuances of the **same** candidate-credential state. It
never lets an older proof activate an identity after its candidate credential
has been replaced:

```text
candidate A + token A → registration restart → candidate B
token A can no longer activate the identity
```

Only a valid verification proof compatible with the current candidate
credential can activate. Candidate password material is never placed in
intents or tokens to achieve this.

**Resend is not restart.** A verification-email resend does not change the
candidate credential or the pending identity and does not reset the cleanup
deadline. It remains governed by D-48, D-49 and D-50 and by the intent
semantics of D-52.

**Activation does not authenticate.** Successful verification moves the
identity from `PENDING_VERIFICATION` to `ACTIVE` and creates **no** session
(D-18). The user then signs in through normal login (§6.4) to obtain a
Layer 1 session. Identity state is not an authentication session.

**Relationship to existing decisions.** D-53 refines, and does not replace:

| Decision | Effect of D-53 |
|---|---|
| D-06 (registration fields) | Unchanged |
| D-07, D-18 (link-based verification, no session) | Unchanged; verifying a pending identity also proves the current candidate credential |
| D-08, D-21 (password policy, Argon2id, breach screening) | Unchanged; apply to every candidate credential, including on restart |
| D-11 (four identity states) | Unchanged |
| D-17 (pending registration ownership) | Clarified: the candidate credential may be replaced by an accepted restart, but replacement never becomes authoritative through token-only activation; an unverified registration still cannot gain durable control through a mailbox click |
| D-29 (password change) | Unchanged; applies to authenticated `ACTIVE` identities only |
| D-45 (pending login) | Unchanged; a pending identity still cannot authenticate |
| D-48 (overlap) | Still valid within one candidate-credential state; proofs never cross a replacement |
| D-49 (timing) | Unchanged |
| D-50, D-52.5 (abuse budget) | Govern accepted restarts and every verification-intent creation |
| D-51 (asynchronous outbox) | Unchanged |
| D-52 (intent and token custody) | Intents and tokens remain credential-independent |

**Not decided by D-53** (implementation detail or open, unless settled
elsewhere): the API request and response schema; frontend screen design; the
password field's `autocomplete` value; verification error wording; the
verification-attempt throttle threshold; the database schema; lock ordering;
the cleanup implementation; whether the full name changes on restart;
detailed legal-consent behaviour on restart (D-20 still applies); the email
provider, templates and outbox worker; provider callbacks (D-52.7);
password-reset behaviour (D-10); MFA and passkeys (§12.1).

---

## 7. Sessions (LOCKED — D-04, D-05, D-15, D-16)

### 7.1 Mechanism

Layer 1 browser authentication uses **server-managed, cookie-based
sessions**. Not used: JWTs in `localStorage` or `sessionStorage`, or any
browser-managed bearer-token authentication. No refresh tokens. Session state
is stored in PostgreSQL; Redis is not introduced without an actual
requirement.

### 7.2 Lifetimes

| Identity | Idle timeout (rolling) | Absolute lifetime |
|---|---|---|
| Normal Layer 1 identity | 30 days | 90 days |
| Identity holding ADMIN | 12 hours | 90 days |

- Closing the browser does not log the user out; active use extends the idle
  window up to the absolute lifetime.
- A continuously active session cannot live indefinitely. At absolute expiry,
  the user authenticates again (D-16).
- Explicit logout is immediate server-side revocation, and clears the cookie.
- The shorter ADMIN idle timeout is a security policy difference, not a
  separate authentication system (D-15).
- No "Remember me" option; persistence is the default.
- Session lifetime is not authentication freshness. In v1, password change
  already requires the current password; any broader re-authentication policy
  for sensitive operations is DEFERRED until such an operation exists.

### 7.3 Session events

| Event | Effect |
|---|---|
| Login | New session |
| Logout | Current session revoked |
| Password reset | All sessions revoked |
| Password change | All sessions revoked; one new session for the changing browser (D-29) |
| Suspend / deactivate | All sessions revoked |
| Restore (`SUSPENDED → ACTIVE`) | Nothing revived; the user signs in again |
| ADMIN granted or removed | All sessions revoked; fresh authentication (D-36) |
| Every authenticated request | Session validity and identity state checked; counts as activity (D-35) |

### 7.4 Cookie and storage requirements (LOCKED as requirements)

- `__Host-` prefixed cookie: `Secure`, `HttpOnly`, `Path=/`, no `Domain`
  attribute, host-scoped to `app.wolvstreet.com`.
- `SameSite` explicitly configured.
- Session tokens are cryptographically random; only their **hashes** are
  stored server-side.

**IMPLEMENTATION DETAIL:** session table columns, token column naming, the
exact `SameSite` value, the cookie name after the prefix, renewal frequency,
rotation mechanics, concurrent-session handling, and expired-session cleanup.
Phase 03A settled these as recorded in §7.5.

### 7.5 Session implementation (Phase 03A — LOCKED where marked)

Phase 03A built the server-side session infrastructure and left it
deliberately **inert**. **Phase 03B** activated it (§7.6): session
login/logout/`/auth/me`, the cookie, Origin/Fetch Metadata checks, JWT, CORS
and bcrypt removal, same-origin `/api/v1`. Implementation:
`backend/app/services/auth_sessions.py`, `backend/app/core/session_cookie.py`,
revision `643cc0a017ba` (see [identity-and-authentication.md](identity-and-authentication.md)).

- **Record.** `auth_session`: `id`, `user_id`, `token_hash`, `created_at`
  (successful password authentication), `last_seen_at`, `absolute_expires_at`,
  `revoked_at`, `revoked_reason`. No IP, user agent, device or browser
  identifier, and no copy of identity state or roles.
- **Token.** 256-bit `secrets.token_urlsafe(32)` (43 base64url characters);
  only its lowercase hex SHA-256 is stored (unique). Malformed tokens are
  refused before hashing or database access. No slow hash, salt, pepper,
  JWT or `id.secret` format: the secret is already uniformly random.
- **Cookie.** `__Host-wolvstreet_session`; `Secure`, `HttpOnly`,
  `SameSite=Strict`, `Path=/`, no `Domain`. Set once at creation; never
  refreshed on renewal.
- **Validity.** `revoked_at IS NULL` AND now < `absolute_expires_at` AND
  now < `last_seen_at` + idle timeout of the identity's *current* roles
  (§7.2) AND identity `ACTIVE` AND email verified — read from the database on
  every use. Unknown, malformed, revoked, expired and inactive are one
  "unauthenticated" outcome; a database failure is an error, not an invalid
  session.
- **Activity and renewal (D-35, D-37).** A request that resolves a valid
  session for an ACTIVE, verified identity is authenticated activity, even if
  authorization then refuses it (403). Activity advances `last_seen_at` at
  most once per **5 minutes**, by one conditional UPDATE that cannot match a
  revoked or absolutely expired session and never changes the absolute
  expiry. No token rotation.
- **Creation and the serialization anchor (D-36, D-39).** Password
  verification runs before any lock. Then, in one short transaction:
  `UserAccount` `FOR SHARE` → re-read → re-check ACTIVE, verified, credential
  hash unchanged → insert → commit. Password change and reset, suspend,
  deactivate and ADMIN grant/removal lock the same row `FOR UPDATE` and revoke
  sessions in the same transaction — including role changes, whose rows live
  in `UserRole` and would otherwise not conflict.
- **Revocation.** Terminal; `revoked_at` and `revoked_reason` are set
  together, once. Reasons: `LOGOUT`, `SIGN_OUT_ALL`, `PASSWORD_RESET`,
  `PASSWORD_CHANGE`, `SUSPENDED`, `DEACTIVATED`, `PRIVILEGE_CHANGE`
  (constrained VARCHAR). Revoke-all is a single bulk UPDATE; rows are kept.
- **Cleanup (D-38).** Asynchronous housekeeping in bounded batches: a session
  is deleted 30 days after it was revoked or expired (absolute or idle), so a
  row lives at most about 90 + 30 days. Validity never depends on cleanup and
  it never runs during authentication.

### 7.6 Browser authentication cutover (Phase 03B — LOCKED: D-40 to D-46)

The canonical record is [WOLVSTREET_Layer1_Phase03B_Browser_Authentication_Cutover.md](WOLVSTREET_Layer1_Phase03B_Browser_Authentication_Cutover.md). In summary:

- **D-40** `app.wolvstreet.com` alone establishes, consumes, renews, revokes
  and clears sessions; `www.wolvstreet.com` never does. Both hosts may route
  `/api/*` for public-safe functionality.
- **D-41** Login attempts are counted in an independent short transaction,
  committed before Argon2id, keyed by trusted client IP + normalised
  identifier as keyed digests; no permanent lockout.
- **D-42** bcrypt compatibility is removed; Argon2id is the only scheme.
- **D-43** 03B is backend/protocol only; frontend authentication UX is a
  later phase.
- **D-44** Exact `Origin` for unsafe methods and Fetch Metadata isolation are
  the request-security boundary, login included; no CSRF token in v1.
- **D-45** Correct password on a pending identity → `403
  email_verification_required`, no session.
- **D-46** Navigation between `www` and `app` is free; the boundary is
  authenticated API access.

---

## 8. Authorization (LOCKED — D-12, D-15, D-19)

### 8.1 Model

- Identity state decides **whether** an identity can authenticate.
  Authorization decides **what** it may do. Participation decides **which
  environments** it belongs to. They are separate.
- An `ACTIVE` identity needs no role to authenticate or to participate.
- The **`MEMBER` role is retired** from the target architecture and is not
  granted to new registrations (D-19).
- Global operator roles: **STAFF**, **MENTOR**, **ADMIN**. Roles are not
  hierarchical.
- **ADMIN** is provisioned only through the controlled administrative/CLI
  process in v1.
- Suspend, restore and deactivate are **ADMIN-only**.

### 8.2 Operators (D-15)

- Operators use the same WOLVSTREET identity and the same session mechanism as
  every Layer 1 user.
- Admin interface: **`app.wolvstreet.com/admin`**, gated by authorization.
- No separate admin authentication system and no admin bearer tokens in v1.
- ADMIN sessions use the shorter idle timeout (§7.2).

### 8.3 Environment authority

- Environment-specific authority belongs to each environment's own domain
  records (for example Academy's participant record and its own status).
- Not introduced in v1: `ProductMembership`, `EnvironmentMembership`, generic
  permission tables, or generic policy engines — unless a future architecture
  decision explicitly requires them.
- Detailed Academy, Lab, Floor and Mind participation schemas are DEFERRED to
  each environment's product architecture.

---

## 9. Legal consent (LOCKED — D-20)

- Registration requires acceptance of the applicable **Terms of Service** and
  **Privacy Policy**.
- The accepted versions are recorded as an **append-only** legal-consent
  artifact. Conceptual record:

  | Field | Meaning |
  |---|---|
  | identity | Who accepted |
  | document type | Terms of Service or Privacy Policy |
  | document version | Stable application/configuration identifier of the version |
  | accepted timestamp | When |

- IP address and user agent are **not** collected for this record in v1.
- The Terms and Privacy documents must have published, identifiable versions
  reachable from the public WOLVSTREET site.
- **Launch prerequisite:** public registration is not launch-ready until the
  applicable Terms and Privacy pages exist (§13, C-21).
- This identity-level consent is separate from any environment-specific event
  acknowledgement or participation consent (for example Academy OQ-4).
- Re-acceptance when a document changes is DEFERRED.

*(Clarified for D-17 pending cleanup, §5.2: append-only governs how
acceptance is recorded. Removing an abandoned, never-activated pending
identity removes its consent records with it, atomically; this is the only
case in which consent records are deleted. Retention for identities that
became `ACTIVE` remains deferred (§12.1).)*

---

## 10. Public → authenticated transition (LOCKED — D-02, D-18)

```text
Academy event
  www.wolvstreet.com/academy/events/example
    → Register
    → app.wolvstreet.com (typed intent: Academy event registration)
    → authenticate / create identity (→ verify → login, same browser)
    → return to the intended destination
    → complete registration

Generic Access
  www.wolvstreet.com/access → app.wolvstreet.com → authenticate if required → Layer 1 home

Lab
  www.wolvstreet.com/lab → Apply → app.wolvstreet.com → authenticate → Lab application context
```

Return intent must:

- be **typed/known**;
- resolve only to **internal** WOLVSTREET destinations;
- never accept arbitrary external URLs;
- never create an open redirect.

Continuation:

- **Same browser:** intent may survive verification and login.
- **Cross-device:** not required in v1; the user lands on the Layer 1 home.

**IMPLEMENTATION DETAIL:** the intent format and the storage/transport of the
short-lived intent state (it is never a credential).

*(Representation, Issue #94 — implementation guidance under D-18, no decision
added. The frontend module implements it: `frontend/src/intent/returnIntent.js`, Issue #98 slice C. Its one kind has no destination yet, so end-to-end resumption is not implemented.)*

- **Typed, never a location.** An intent is `{kind, params}`. `kind` comes
  from a closed frontend registry; each kind has strictly validated params,
  and the application maps the kind to an internal route. Intent data is
  never used as a URL or path, and no API route accepts a `return_to`,
  `next` or redirect parameter; the backend never redirects. Registry v1 has
  one kind: `academy.event.register` with `slug` matching
  `^[a-z0-9-]{1,100}$`. Kinds are added only with their flows.
- **One active intent per browser.** It is one versioned `localStorage`
  record, `{v: 1, kind, params, created_at}`: non-secret navigation state,
  never a password, token, session identifier or email address. Per-tab
  independent intents are deferred.
- **Written only deliberately.** Only entry to the application host through
  an intent-bearing link (`?intent=<kind>&<params>`, from a `www` CTA or an
  in-app CTA) writes it. A valid intent replaces the existing record (last
  deliberate entry wins); an unknown or malformed one is ignored and leaves
  the record untouched; the parameters are then removed from the address
  bar. No other page load writes or clears it, so opening the verification
  link in a new tab cannot destroy or substitute it.
- **Read after authentication.** After a successful sign-in, or when a
  signed-in user enters with an intent, the record is validated (version,
  kind, params, expiry) and the user is routed to the mapped destination.
  The record is cleared when that destination renders. The destination
  re-checks identity, participation and authorization and asks for
  confirmation; it never completes an action by itself. An invalid or
  expired record is deleted and the user lands on the Layer 1 home.
- **Bounded.** The record expires 60 minutes after `created_at` and is never
  refreshed. It is cleared on consumption, on expiry or invalidity when
  read, on visible cancellation and on explicit logout; an ordinary 401
  does not clear it.
- **Same browser only.** Verification on another device lands on the Layer 1
  home; nothing is transferred.

---

## 11. Security requirements

### 11.1 Architecture requirements (LOCKED)

1. No JWT or `localStorage`/`sessionStorage` browser authentication.
2. `__Host-` session cookie: `Secure`, `HttpOnly`, `Path=/`, no `Domain`,
   explicit `SameSite`, host-scoped to `app.wolvstreet.com`.
3. Server-side sessions; only session-token hashes stored; tokens
   cryptographically random.
4. Server-side revocation; identity state checked on every authenticated
   request.
5. **Explicit CSRF/origin protection appropriate to the same-site sibling
   subdomain topology.** `www.wolvstreet.com` and `app.wolvstreet.com` are the
   *same site*, so `SameSite` alone does not stop requests that originate from
   a sibling subdomain. State-changing requests, including login, must be
   verified as originating from the `app.wolvstreet.com` origin.
6. No state-changing GET endpoints.
7. Generic authentication responses wherever account enumeration is possible
   (registration, login, reset request).
8. Rate limiting and progressive throttling for login, registration,
   verification resend, reset request and reset completion.
9. Argon2id password hashing; no plaintext or reversible passwords.
10. Single-use, hashed, time-limited verification and reset tokens.
11. Reset and password change revoke all sessions; password change then
    issues one new session to the changing browser (D-29).
12. No automatic login after verification or reset.
13. Validated, typed return intent; no open redirects.
14. Verification tokens are carried in the URL fragment, not the request URL.
15. Tokens and passwords are never logged, returned in API responses, or
    exposed through email-provider failures.
16. CAPTCHA only when abuse evidence warrants it.

### 11.2 Implementation guidance (non-binding)

From the Completion Audit; implementation may refine these without Council
review, provided §11.1 holds.

- CSRF/origin check: for unsafe methods, require `Sec-Fetch-Site: same-origin`,
  falling back to an exact `Origin` match; require a JSON content type. No
  CSRF token is needed with this approach. *(Settled by D-44, §7.6: exact
  `Origin` is always required for unsafe methods, Fetch Metadata also guards
  safe methods, and JSON is not treated as a defence.)*
- `SameSite=Strict` is viable because the authenticated SPA's HTML is not
  personalised; `Lax` is an acceptable fallback.
- Throttle per email and per client IP with progressive delays; avoid hard
  account lockout (which would let anyone lock a victim out).
- Use a dummy Argon2id verification for unknown emails so response time does
  not reveal accounts; send email after the database commit so timing does not
  differ.
- Consider the memory cost of Argon2id multiplied by concurrent request
  workers when choosing parameters.
- `Referrer-Policy: no-referrer` on authentication pages; standard security
  headers.
- Structured security logging of authentication events without secrets.

---

## 12. Deferred, implementation-level and resolved items

### 12.1 DEFERRED (not designed now)

- MFA; passkeys.
- Google/Apple/social or federated login; magic-link login; email-OTP login
  (email OTP may later serve recovery or additional verification).
- Username; phone number or phone authentication.
- Email-change workflow (email is not changeable in v1).
- Self-service deactivation; deletion, anonymization and retention
  architecture.
- Re-acceptance of changed Terms or Privacy versions.
- Generic RBAC or permission engine; environment-specific roles.
- Device/session management UI; risk engine; CAPTCHA before evidence of abuse.
- Broader re-authentication policy for sensitive operations.
- Redis; outbox or event bus. *(A PostgreSQL-backed outbox for transactional
  security email is adopted by D-51, §6.8; Redis and distributed event buses
  remain deferred.)*
- Transactional-email provider callbacks: delivery webhooks, bounce and
  complaint callbacks, WOLVSTREET-side suppression lists, mailbox-delivery
  tracking, open/click tracking (D-52.7, §6.9).
- External or mobile API authentication; refresh tokens; `api.wolvstreet.com`.
- Layers 2, 3 and 4 authentication.
- Detailed Academy/Lab/Floor/Mind participation or membership schemas.
- Layer 1 relationship aggregation and home UX (frontend FQ-24).

### 12.2 Remaining OPEN items — implementation level only

These are decided during implementation and need Council review only if they
expose a genuine architectural conflict:

- exact session table columns and token column naming;
- exact Argon2id parameters, after host benchmarking;
- exact rate-limit implementation and thresholds;
- exact transactional email adapter, templates and failure handling (failure
  semantics within D-51 and D-52; outbox schema, backoff and retry limits remain
  implementation detail; the send-deadline duration is operational
  configuration);
- exact return-intent format and intent-state storage *(representation guidance
  settled in §10, Issue #94)*;
- exact mechanism for restarting a pending registration (within D-17)
  *(architectural semantics settled by D-53, §6.10; schema, lock ordering and
  API shape remain implementation detail)*;
- exact verification-link expiry *(settled by D-49)*;
- exact verification resend budget (operational configuration within D-50);
- exact migration mechanics (forward migration only; §13.2);
- exact frontend build and deployment configuration;
- exact error wording;
- exact logging implementation;
- exact security-header configuration;
- exact CSRF/origin-check mechanism (within §11.1 item 5);
- whether and when to separate profile fields physically (within D-13).

### 12.3 Resolution of open questions from the first revision

The first revision of this document listed open questions as §8.1–§8.9. Their
resolution:

| Earlier open question | Resolution |
|---|---|
| §8.1 Identity/profile vs participation data | Resolved by **D-13** (identity/profile) and **D-19** (participation in domain records); consent record by **D-20** |
| §8.2 Lifecycle details (extra transitions, who deactivates, restarting pending, `DISABLED` mapping) | Resolved by **D-17** and **D-19**. Undrawn transitions are not defined in v1 (§5.1) |
| §8.3 Participation and authorization models | Resolved for v1 by **D-15** and **D-19**. Environment participation schemas are DEFERRED to each environment |
| §8.4 Session and credential implementation details | Lifetimes resolved by **D-15** and **D-16**; breach checking by **D-21**; cookie and CSRF requirements in §11.1. The rest are implementation details (§12.2) |
| §8.5 Return-intent mechanism | Resolved by **D-18**; storage is an implementation detail |
| §8.6 Email delivery and manual recovery | Delivery resolved by **D-22**. Manual support recovery stays an operational policy outside this architecture |
| §8.7 Account deletion and data retention | DEFERRED |
| §8.8 MFA and passkeys | DEFERRED |
| §8.9 External identity providers | DEFERRED |

---

## 13. Existing repository conflicts

### 13.1 Current implementation vs target

**CURRENT** describes the repository on `dev` after Phase 03C, the
recording of D-53 (2026-10-06, `e23dc0f`) and slice 1 of the V2
pending-registration lifecycle (2026-10-07, revision `fbf22b5d1b4c`), as
recorded in
[identity-and-authentication.md](identity-and-authentication.md) and verified
against `backend/app` and `frontend/src`.

Summary of the current state against this architecture:

- **IMPLEMENTED:** the identity foundation (four states, roles without
  `MEMBER`, `legal_consent` table), credentials (D-08, D-21, D-42), server-side
  sessions and their concurrency protections (§7.5), browser authentication
  with login, logout and `/auth/me` (§7.6), login throttling (D-41), the
  Origin + Fetch Metadata guard (D-44), pending-identity login refusal (D-45)
  and authenticated password change (D-29); and **pending-lifecycle slice 1**:
  registration with Terms/Privacy consent capture (D-20), registration restart
  with candidate-credential replacement (D-53), the durable verification-email
  intent committed atomically with the identity change (the originating side
  of the D-51 outbox, D-52.2 cancellation, D-52.6 state), the restart's
  verification-email abuse control (D-49 cooldown and D-50/D-52.5 budget of
  committed intents, under the identity lock) and a request-level
  registration limit (D-50), and two-proof activation under the identity
  anchor, refused without recorded D-20 consent, with a verification-attempt
  throttle (D-36, D-39, D-41 pattern, D-53).
- **IMPLEMENTED (pending-lifecycle slice 2, revision `5c8e2a7d4f19`):** the
  security-email worker (`services/security_email_worker.py`) and provider
  abstraction (`services/security_email_delivery.py`), following the agreed
  [delivery processing protocol](WOLVSTREET_Security_Email_Delivery_Processing_Protocol_Discussion.md)
  P-1 to P-15. T1, under the identity lock, re-checks validity, claims an
  attempt (lease in `next_attempt_at`, fence `attempt_count`) and commits the
  digest of a send-time token. The provider call runs only after that
  commit is confirmed, with nothing open. T2 records the outcome, with
  SENT unfenced while PENDING, fenced retry and failure, and no
  resurrection. The 30-minute token lifetime is configured (D-49).
- **IMPLEMENTED (pending-lifecycle slice 3, no migration):** verification-email
  resend, `POST /api/v1/auth/resend-verification` (generic 202, per-IP
  request limit, the shared D-49/D-50/D-52.5 per-identity gate, merge into an
  unsent intent that can still send, replacement of an exhausted one), and the
  D-48 bounded overlap: one verification intent is one issuance (D-52.3); it
  materialises in the worker T1 that commits its first token, which caps the
  identity's other issuances' unconsumed tokens at that time + 10 minutes
  (`EMAIL_VERIFICATION_TOKEN_OVERLAP_SECONDS`, D-49). Agreed in the
  [delivery processing protocol](WOLVSTREET_Security_Email_Delivery_Processing_Protocol_Discussion.md)
  (§7.4, §7.5, Q4, F-3); no decision added.
- **NOT IMPLEMENTED:** a provider adapter for a transactional email vendor
  (vendor not selected, D-22), so no real inbox receives a security email
  (C-20). For development and test only, the local SMTP catcher provider
  (`services/security_email_local_smtp.py`, Issue #90 task B, delivery
  protocol Q12) lets the worker run end to end against a catcher on the
  same machine; it is refused at startup unless explicitly enabled with
  `ENVIRONMENT` explicitly development or test and a loopback host.
  Otherwise the worker's entrypoint refuses to start. An operational
  provider-configuration breaker and alerting are deferred.
- **IMPLEMENTED (pending-lifecycle slice 4, no migration):** D-17 pending
  cleanup, `delete_expired_pending_identities` in `services/identity.py`. A
  bounded pass of one short transaction per identity: candidates (oldest
  first) are a hint; each identity is locked `FOR UPDATE SKIP LOCKED`, `now`
  is read after the lock and eligibility (`PENDING_VERIFICATION`, no verified
  address, `now` ≥ `created_at` + 7 days) is re-checked on the fresh row; then
  its `legal_consent` and `userrole` rows and the identity are deleted, and
  the existing cascades remove its intents, tokens and sessions (D-52.6). A
  concurrent verification, restart, resend or worker T1 serialises on the
  identity row; whichever commits first wins. Run, with session and
  throttle cleanup, by the maintenance entrypoint
  (`python -m app.scripts.maintenance`, Issue #90 task A), which reports a
  pass that leaves eligible identities behind as incomplete; nothing
  schedules it, and correctness does not depend on when a pass runs. No
  decision added.
- **IMPLEMENTED (since 2026-10-14 checkpoint):** password reset (D-10):
  backend `POST /auth/password-reset/request` and `/complete` (G-2A,
  Issue #136; `backend/app/api/routes/auth.py`) and the `/auth/forgot` and
  `/auth/reset` pages (G-2B, Issue #138; `frontend/src/pages/app/ForgotPassword.jsx`,
  `ResetPassword.jsx`); ADMIN suspend and restore routes under
  `/admin/identities` (G-3A, Issue #140; `backend/app/api/routes/identity_admin.py`)
  and the `/admin/identities` console screen (G-3B, Issue #142;
  `frontend/src/pages/admin/AdminIdentities.jsx`); the frontend
  authentication lifecycle (Issue #98, see the Browser contract row). Real
  delivery of reset email outside development and test still waits for the
  vendor adapter (C-20).
- **TARGET, NOT IMPLEMENTED:** a deactivation route and admin-on-admin
  lifecycle actions (§13.1 *Identity states*). Exact API, schema, locking,
  provider and worker details remain implementation detail (§12.2) unless a
  decision constrains them.

| Area | Current implementation | Target |
|---|---|---|
| Registration endpoint | `POST /api/v1/auth/register` `{email, password, full_name, accepted_terms_of_service_version, accepted_privacy_policy_version}` → generic 202; candidate password screened and hashed before one short transaction on the identity row; commits identity change + consent + verification-email intent together; generates no token and sends nothing (slice 1) | Lifecycle semantics locked by D-06, D-17, D-20, D-47 to D-53 (§5.2, §6.1, §6.10); endpoint path and request/response shape are implementation detail |
| State after registration | `PENDING_VERIFICATION`, no role (Phase 01, revision `38eeed05f0b0`) | `PENDING_VERIFICATION`; no role (D-19) |
| Repeat registration, existing address | `PENDING_VERIFICATION`: restart — replaces the candidate credential and full name, deletes unconsumed verification tokens, cancels unsent verification intents, records consent, commits a new intent; `created_at` (pending lifetime start) unchanged. Any other state: nothing changes. Same response either way. A restart is first checked, under the identity lock and before any change, against the D-49 cooldown and the D-50/D-52.5 budget of committed verification intents (every state counts); a refused restart changes nothing | Single pending identity, restartable through email ownership (D-17); an accepted restart atomically replaces the candidate credential, invalidates earlier verification proofs and commits a new verification intent, without extending the 7-day pending lifetime (D-53) |
| Identity states | Four states persisted (Phase 01); `DISABLED` migrated to `DEACTIVATED`; suspend/restore/deactivate exist as services that lock the identity and revoke sessions; suspend and restore are exposed ADMIN-only under `/admin/identities` (G-3A) and in the `/admin/identities` console (G-3B), refusing self-targets and identities holding ADMIN; deactivation has no route | Four states (D-11); ADMIN-only operations (D-19) |
| Terms / Privacy acceptance | Required at registration and restart: the submitted versions must equal the configured `TERMS_OF_SERVICE_VERSION` / `PRIVACY_POLICY_VERSION` (none configured ⇒ no registration accepted); two append-only `legal_consent` rows per accepted registration | Required; append-only consent record (D-20) |
| Verification token | Not generated by registration. Generated only by the security-email worker at send time (slice 2), one per committed attempt, its SHA-256 digest committed before the plaintext leaves; each belongs to its verification-email intent (`intent_id`, the D-52.3 issuance), so retries add tokens to the same issuance without superseding earlier ones; 30-minute lifetime from generation (`EMAIL_VERIFICATION_TOKEN_LIFETIME_SECONDS`, D-49); single-use; deleted on restart and on activation (D-52.2). **D-48 overlap implemented (slice 3):** the worker T1 that commits an intent's first token (`attempt_count` 0 → 1) — and only that T1 — sets the identity's other intents' unconsumed tokens to `LEAST(expires_at, now + 10 min)` (`EMAIL_VERIFICATION_TOKEN_OVERLAP_SECONDS`); never on intent commit, provider acceptance or a retry; verification itself is unchanged (validity stays a property of the token row, P-13) | Link with fragment token; no session (D-18); 30 min lifetime, bounded overlap within one candidate-credential state (D-48, D-49, D-53); generated at asynchronous send time (D-52.1) |
| Verification delivery | Durable `security_email_intent` outbox rows committed with the identity change (slice 1); processed asynchronously by the security-email worker (slice 2): send-time validity re-check under the identity lock (D-52.2), lease and attempt fence, retries with capped jittered backoff within the attempt limit and the send deadline, SENT / FAILED (PERMANENT or RETRIES_EXHAUSTED) / CANCELLED, at-least-once (D-51). Provider abstraction with four normalised outcomes (D-51 classes; invalid configuration is Permanent). **No vendor adapter yet**, so no real inbox receives anything (C-20); a local SMTP catcher provider exists for development and test only | Transactional email (D-22) |
| Verification activation | `POST /auth/verify-email {token, password}`: attempt counted per client IP first; token read and candidate password verified with nothing open; then the `UserAccount` row is locked `FOR UPDATE`, state and credential hash re-checked, the token locked, re-checked and consumed, the identity activated, other tokens deleted and unsent intents cancelled — one transaction; refused without recorded D-20 consent; no session — **implemented** (D-53) | Two-proof activation: valid token **and** proof of the current candidate credential; final transition under the identity serialization anchor with re-checks; no session created (D-18, D-53) |
| Pending candidate credential | `UserAccount.hashed_password` (Argon2id) of the pending identity, replaced only by an accepted restart, becoming the normal credential on activation; pending identity cannot authenticate (D-45) or change its password — **implemented** | One candidate credential per pending identity, replaceable only by an accepted restart, becoming the normal credential on activation (D-53) |
| Pending cleanup | `delete_expired_pending_identities` (slice 4): per identity, lock `FOR UPDATE SKIP LOCKED`, re-check `PENDING_VERIFICATION`, unverified and `now` ≥ `created_at` + 7 days, delete its consent and role rows and the identity (intents, tokens and sessions cascade) — one transaction; a locked, vanished or no-longer-eligible identity is skipped; an identity whose deletion fails is rolled back alone. `created_at` is written only at creation, so restart, resend and the worker never move the deadline. Run by the maintenance entrypoint `app/scripts/maintenance.py`; no scheduler — **implemented** | Unverified pending identity removed after 7 days from creation; restart does not extend it (D-17, D-53); its pending-phase consent removed with it (D-17 clarification, §5.2) |
| Resend verification | `POST /api/v1/auth/resend-verification {email}` → one generic 202 for every address and outcome; unauthenticated, no password, no session; request counted per client IP first (429 + `Retry-After`). Then one short transaction under the identity lock: no pending identity with recorded consent → nothing; an unsent verification intent that can still send — waiting, in retry backoff, or under a live lease even past its deadline — → merge, nothing changes (`next_attempt_at` never moved); otherwise the shared D-49/D-50/D-52.5 gate decides: refused → nothing; allowed → an exhausted unsent intent (due, past its send deadline or attempt limit — the worker's P-12 boundary) is first finished as P-12 classifies it (`CANCELLED` if never attempted, else `FAILED/RETRIES_EXHAUSTED`), then a new intent (a new issuance, one budget unit) is committed. Never touches the candidate credential, name, consent, `created_at` or tokens — **implemented** (slice 3) | Rate-limited resend; never changes the candidate credential or pending lifetime (D-48 to D-50, D-52, D-53) |
| Authentication | Server-side cookie session `__Host-wolvstreet_session` on the application host only (Phase 03B, §7.6); `POST /auth/login`, `POST /auth/logout`, `GET /auth/me`; no JWT, no bearer, no `/auth/token` | Cookie session (D-04) — **implemented** |
| Lifetime | 30 d idle / 90 d absolute; ADMIN 12 h idle; renewal at most every 5 min (Phase 03A/03B) | 30 d idle / 90 d absolute; ADMIN 12 h idle (D-16) — **implemented** |
| Logout / revocation | `POST /auth/logout` revokes the presented session and clears the cookie (idempotent); suspend/deactivate and ADMIN changes revoke all sessions | Immediate server-side revocation — **implemented** |
| Password hashing | Argon2id only; bcrypt removed (Phase 03B, D-42) | Argon2id (D-08) — **implemented** |
| Password length | 12–128 characters of the NFKC canonical form, never truncated (credentials foundation, PR #75) | 12–128 characters (D-08) — **implemented** |
| Breached-password check | Local blocklist and contextual checks; Pwned Passwords k-anonymity range lookup, fail-open (PR #75) | Blocklist + k-anonymity (D-21) — **implemented** |
| Password reset / change | Change implemented: `POST /auth/change-password` (Phase 03C, [record](WOLVSTREET_Layer1_Phase03C_Password_Change.md)). **Reset backend implemented (G-2A, Issue #136):** `POST /auth/password-reset/request` (one 202 `{}` for every address; a `PASSWORD_RESET` intent only for an ACTIVE, verified identity) and `POST /auth/password-reset/complete` (consumes one token, stores the new password, revokes every session with `PASSWORD_RESET`, clears the cookie, creates no session, never changes state or reactivates). Tokens in their own `password_reset_token` table, generated by the security-email worker at send time (60 min lifetime, single use, hashed); the newest issuance wins when its first token commits (no D-48 overlap); password change, suspension, deactivation and a successful reset delete outstanding reset tokens and cancel unsent reset intents (D-52.2). **Reset pages implemented (G-2B, Issue #138):** `/auth/forgot` (request) and `/auth/reset` (the reset link's consumer); delivery outside development and test is still blocked on the vendor (C-20) | D-10, D-29, D-52 |
| Rate limiting | Login: per client IP + identifier and per client IP, independent transaction before Argon2id (Phase 03B, D-41). Password change: current-password check per identity, same pattern (Phase 03C). Email verification and registration: per client IP, same pattern, before any Argon2id work (slice 1). Restart and resend: one shared per-identity cooldown and committed-intent budget (slices 1 and 3). Resend: per client IP, same pattern, before any identity work (slice 3). Password reset: request and completion each per client IP, same pattern, before any identity work; per identity, its own cooldown and committed-intent budget (G-2A) | Required (§11.1) |
| Browser API | Relative same-origin `/api/v1`; no API URL configuration (Phase 03B) | Relative `/api/v1` (D-14) — **implemented** |
| Browser contract | Issue #94: `GET /auth/registration-terms` returns only the published Terms/Privacy versions (`503 registration_unavailable` while either is unpublished); verification link `APP_ORIGIN/auth/verify#token=…`, `/auth/reset#token=…` reserved; every deliberate error is `{"detail": {"code", "message"}}` with stable codes, generic answers one code and one body across causes; request-validation errors keep FastAPI's list without `input` or `ctx`; the frontend handles the verification link, consent discovery and the stable codes (Issue #98); return intent: the frontend module is implemented (Issue #98 slice C, `frontend/src/intent/returnIntent.js`), and `academy.event.register` resumes to the event-registration destination `/my-academy/register/:slug`, which re-checks everything and registers only on explicit confirmation (Issue #106 Slice D-b) | Frontend link handling (§6.2), D-20 consent, enumeration resistance (D-09, D-10, D-17), typed return intent (D-18, §10) — **implemented**, including end-to-end D-18 resumption |
| CORS | Removed; replaced by the Origin / Fetch Metadata guard (Phase 03B, D-44) | Not part of the architecture (D-14) — **implemented** |
| Admin UI | ADMIN-only console at `/admin` on the application host: the Academy admin (Issue #106 Milestones B-1 to B-3) and `/admin/identities` (G-3B, Issue #142); `frontend/src/pages/admin/AdminRoutes.jsx` | `app.wolvstreet.com/admin` (D-15) — **implemented** for these screens |

D-53 is **implemented** for registration restart — including its
verification-email abuse controls (D-49, D-50, D-52.5) — and for
credential-proven activation (C-09, C-22 resolved).

Self-registered users currently cannot complete verification and login
outside development and test. No provider adapter for a transactional email
vendor exists yet: the security-email worker is implemented, but nothing
delivers its emails except the local SMTP catcher provider (C-20). An accepted
registration or resend (202) therefore says nothing about delivery.

Account creation is available on its own and in context. FQ-20 (frontend
UX specification §12.4) was **reversed** on 2026-10-12 in Issue #106, and the
frontend implements it (PR #125): the application host's Access screen pairs
Sign in with Create WOLVSTREET ID, and `/auth/register` creates one global
WOLVSTREET ID with or without an `academy.event.register` intent. With an
event intent it keeps the event in context, and only for an event that can be
registered for now (F-1, PR #123). No Layer 1 change was needed:
`POST /auth/register` was always public and is not coupled to Academy.
Creating an ID, verifying or signing in never registers anyone for an event
or grants participation in any environment. In production account creation
stays closed until the Terms/Privacy pages exist (C-21) and a verification
email provider works (C-20, D-22): with no Terms/Privacy version configured,
discovery answers 503 and the form is disabled.

The Academy event-registration destination is implemented (Issue #106
Slice D-b): `/my-academy/register/:slug` on the application host. The public
Register action is an intent-bearing entry to it, shown only while the
backend reports registration open. Anonymous visitors get the bridge (Sign in
or Create WOLVSTREET ID, both keeping the intent), offered only while the
event can be registered for (F-1). Signed in, the page
re-reads the event, the published participation-policy version (Academy OQ-4,
`GET /academy/participation-policy`) and the caller's registrations, and
registers only on an explicit, initially unticked acknowledgement of exactly
the discovered version; the backend records it with the registration in one
transaction (Academy spec §9.9). The intent is consumed when the confirmation
renders. A verification completed on another device, or after the intent's
60 minutes, lands on the Layer 1 home with a way back to the event.

Development and test run it in the Academy draft mode (§9.9.3). In production
no policy version is published, so no event reports registration open, no
Register action is shown and registration stays closed until the participant
wording is reviewed and published.

### 13.2 Conflict register

None of these is resolved by this document. "Direction" names the decision
that now settles the target; the repository change still has to happen.

| # | Topic | Existing behaviour / documentation | Direction | Status |
|---|---|---|---|---|
| C-01 | Name of Layer 1 | [WOLVSTREET_ARCHITECTURE.md](WOLVSTREET_ARCHITECTURE.md) §2, §3.1, §10 name it the **Development** layer, replacing "Participation" | This document uses "Participation" | Upstream naming decision needed |
| C-02 | Name of Layer 4 | WOLVSTREET_ARCHITECTURE.md §3.4, §10: **Future Financial Network** | Naming only; Layer 4 out of scope | Upstream naming decision needed |
| C-03 | Authenticated environment location | Product Architecture v2 §48.1 and PD-8, WOLVSTREET_ARCHITECTURE.md §9.3, frontend FQ-01/§16.4 list the Portal location as **open** | D-02, D-14, D-15 lock `app.wolvstreet.com` (and `/admin`) | Adopt into Product Architecture v2 and close FQ-01, after confirming `app.wolvstreet.com` is the conceptual "Portal" |
| C-04 | Password hashing | `core/security.py`, identity note: bcrypt via passlib (`bcrypt` pinned to 4.0.1) | D-08: Argon2id | **Resolved (Phase 03B, D-42):** bcrypt removed without a migration path (no real credentials existed) |
| C-05 | Password maximum | `services/identity.py`, identity note: ≤ 72 UTF-8 bytes | D-08: 128 characters | **Resolved (credentials foundation, PR #75):** 12–128 characters |
| C-06 | Breached-password screening | Identity note: "not part of the policy" | D-21 | **Resolved (credentials foundation, PR #75):** blocklist + k-anonymity check; identity note updated |
| C-07 | Identity states | `AccountStatus` = `ACTIVE`/`DISABLED`; identity note: "Email verification is a separate identity fact, **not** an account status"; Academy spec describes identity as `ACTIVE / DISABLED` | D-11; D-19: `DISABLED` → `DEACTIVATED` | **Resolved in code (revision `38eeed05f0b0`):** four states, `DISABLED` mapped forward. The Academy specification still describes `ACTIVE / DISABLED` (documentation only) |
| C-08 | Role at registration | `register_account` grants `MEMBER`; identity note prescribes `MEMBER` for onboarding | D-19: `MEMBER` retired | **Resolved in code (revision `38eeed05f0b0`):** registration grants no role, `MEMBER` removed from `identityrole`; identity notes updated. `WOLVSTREET_ARCHITECTURE.md`, the Academy and the Lab specifications still mention `MEMBER` (documentation only) |
| C-09 | Restarting a pending registration | Repeat registration issues no token; an address squatted by an unverified registration cannot be reclaimed | D-17, D-53 (accepted restart replaces the candidate credential atomically; pending lifetime not extended) | **Resolved (pending-lifecycle slice 1, revision `fbf22b5d1b4c`):** restart implemented with its D-49/D-50 abuse controls |
| C-10 | Terms / Privacy acceptance | `RegistrationRequest` accepts only email, password, full name | D-20 | **Resolved (pending-lifecycle slice 1):** accepted versions required and recorded; publishing the versions remains C-21 |
| C-11 | Out-of-date frontend references | Identity note refers to `frontend/src/auth/adminSession.js`; frontend design spec §2 and §16.4 describe `localStorage` tokens and an admin `/login`. None exist in `frontend/src` | — | Correct those documents |
| C-12 | Admin registration of unverified identities | Academy admin "register on behalf" checks only `is_active` | Once pending identities are not `ACTIVE`, that check excludes them | **Resolved:** pending identities are refused; covered by `tests/test_academy_participant_services.py` |
| C-13 | Bearer JWT authentication | `core/deps.py` (`OAuth2PasswordBearer`), `/auth/login` and `/auth/token` return tokens, `python-jose`, `JWT_SECRET_KEY` validation | D-04, D-15 | **Resolved (Phase 03B, D-43):** removed; cookie sessions only |
| C-14 | CORS | `config.py` requires `CORS_ORIGINS` in production; `main.py` enables `CORSMiddleware` with credentials | D-14 | **Resolved (Phase 03B):** removed; `APP_ORIGIN` + D-44 guard |
| C-15 | Absolute API URL | `frontend/vite.config.js` requires an absolute HTTPS `VITE_API_BASE_URL`; `api/client.js` defaults to `http://localhost:8000/api/v1` | D-14: relative `/api/v1` | **Resolved (Phase 03B):** relative `/api/v1`; dev proxy keeps `Host` |
| C-16 | Out-of-date technical notes | `identity-product-participant-boundary.md` says no participant record exists (`AcademyParticipant` exists); `authorization-boundaries.md` says layer 3 is empty (`core/academy_access.py` exists); `UserAccount` docstring says there is no public signup endpoint | — | **Partly resolved (2026-10-06):** the boundary note and the docstring are corrected; the introductory note of `authorization-boundaries.md` still says layer 3 is empty |
| C-17 | Legacy placeholders | `apps/wolvs/README.md` describes the retired social trading network; `apps/web/README.md` links an archived architecture, a "lead flow" and a protected admin app | Legacy context; not a design input | Correct or retire separately |
| C-18 | Tests encoding the current model | `test_auth.py` (OAuth2 form, bearer, OpenAPI scheme), `test_identity_auth.py` (token claims and revocation), `test_identity_registration.py` (ACTIVE unverified MEMBER, duplicate address unchanged, 72-byte policy), `test_production_readiness.py` (CORS, token claims), `test_academy_api.py` (bearer headers) | Target architecture | **Resolved (Phase 03B):** rewritten around cookie sessions; JWT, CORS and bcrypt tests removed |
| C-19 | Admin provisioning script | `scripts/create_admin.py` accepts 8-character passwords outside staging/production and enforces the 72-byte bcrypt limit | D-08, D-15 | **Resolved (credentials foundation, PR #75):** `create_admin` applies the shared password policy |
| C-20 | Email delivery | No transactional email capability exists | D-22 | **Partly resolved (pending-lifecycle slice 2):** the security-email worker, provider abstraction and send-time token generation are implemented; a vendor adapter remains (implementation and procurement) |
| C-21 | Legal pages | No Terms or Privacy pages exist (`frontend/src/content/site.js`: "there are no legal pages yet") | D-20 | **Launch blocker** for public registration |
| C-22 | Verification and registration token handling | `verify_email` (`services/identity.py`) activates on the token alone, locks only the token row (not the `UserAccount` anchor) and leaves other outstanding tokens valid; `issue_email_verification_token` generates the token synchronously in the registration transaction and deletes earlier unconsumed tokens; `register_account` and the `/auth/register` route describe that synchronous token as the hand-off point for future email delivery | D-36, D-48, D-49, D-52.1, D-52.2, D-53 | **Resolved (pending-lifecycle slice 1):** two-proof activation under the `UserAccount` anchor; no token generated at registration; tokens bound to their intent; code comments corrected |
| C-23 | Verification link path | The security-email worker built `APP_ORIGIN/verify-email#token=…` (`VERIFICATION_LINK_PATH`, `services/security_email_delivery.py`), and [identity-and-authentication.md](identity-and-authentication.md) documented it, against §6.2's `app.wolvstreet.com/auth/verify#token=…` | §6.2 (D-07, D-18) | **Resolved (Issue #94):** the link is `APP_ORIGIN/auth/verify#token=…`; no vendor had sent a link, so nothing needed compatibility |

Consistent with existing documentation (no conflict): one identity across the
ecosystem; no per-product accounts; no generic `ProductMembership` table;
identity ≠ participation ≠ authorization; contextual, intent-driven
authentication with no global `Sign Up | Log In`; login requires a verified
email; generic responses against enumeration; no password composition rules;
Academy participation owned by Academy's own participant record.

---

## 14. Decision history

Numbering is this document's own. D-01 to D-12 preserve the conceptual order
of the initial architecture discussion. D-13 to D-22 were finalised by the
Architecture Council after the Completion Audit. D-01 to D-46 were recorded on
2026-10-02; D-47 to D-53 on 2026-10-06. Earlier entries are not rewritten; where a later decision refines
one, the later entry says so.

| # | Decision | Section | Refines / relates to |
|---|---|---|---|
| D-01 | Unified Layer 1 WOLVSTREET identity: one person → one identity → multiple environment relationships | §3.1 | — |
| D-02 | Authenticated Layer 1 application at `app.wolvstreet.com`; public website at `www.wolvstreet.com`; contextual, validated entry from public to authenticated | §3.2, §10 | — |
| D-03 | Same-origin `/api/*` reverse-proxied to FastAPI; no cross-origin `api.wolvstreet.com` dependency for the browser | §3.2 | Extended by D-14 |
| D-04 | Server-managed cookie sessions (`HttpOnly`, `Secure`, explicit `SameSite`, host-scoped); no browser-stored JWTs; PostgreSQL-backed sessions acceptable; no Redis by default | §7.1 | — |
| D-05 | Persistent rolling 30-day inactivity session; immediate revocation on logout; re-authentication for sensitive operations | §7.2 | Refined by D-15, D-16 |
| D-06 | Minimal identity registration: full name, email, password, Terms and Privacy versions accepted and recorded | §4.1 | Refined by D-13, D-20 |
| D-07 | Email verification by single-use, hashed, time-limited link | §6.2 | Refined by D-18 |
| D-08 | Password policy 12–128 characters, no composition rules, compromised passwords rejected, no truncation, no expiry; Argon2id storage | §6.3 | Refined by D-21 |
| D-09 | Login with verified email + password; no social, federated or magic-link login in v1; throttling and anti-enumeration | §6.4 | Refined by D-17 (pending login) |
| D-10 | Recovery by one-time reset link (~1 hour); reset revokes all sessions and does not sign in; password change preserves only the current session | §6.5, §6.6 | — |
| D-11 | Four-state identity lifecycle: `PENDING_VERIFICATION`, `ACTIVE`, `SUSPENDED`, `DEACTIVATED` | §5 | Refined by D-17, D-19 |
| D-12 | Identity state, participation and authorization are independent dimensions | §3.1, §8 | Reaffirmed by D-19 |
| D-13 | Identity / Profile conceptual separation: identity holds authentication identifier, credential, lifecycle and verification state, and security metadata; profile holds person-facing information; `full_name` is profile; no separate tables required in v1 | §4 | Refines D-06 |
| D-14 | Layer 1 frontend and API topology: `www` public and `app` authenticated hosts both use same-origin `/api/*` to the backend; relative `/api/v1`; no browser CORS; one codebase may produce separate builds; no infrastructure product locked | §3.2 | Extends D-02, D-03 |
| D-15 | Operator/admin authentication: same identity and session mechanism; admin interface at `app.wolvstreet.com/admin`; no separate admin authentication or admin bearer tokens; roles STAFF, MENTOR, ADMIN; ADMIN provisioned by controlled CLI process; ADMIN sessions 12-hour idle, 90-day absolute | §7.2, §8.2 | Refines D-05 |
| D-16 | Absolute session lifetime: normal sessions 30-day idle + 90-day absolute; ADMIN sessions 12-hour idle + 90-day absolute; re-authentication at absolute expiry; logout remains immediate revocation | §7.2 | Refines D-05 |
| D-17 | Pending verification / registration ownership: email ownership is authoritative; one pending identity per address; generic responses; restart through email-ownership verification; unverified attempts never gain durable control; owner can establish the credential once ownership is proven; outstanding tokens invalidated on restart; cleanup after 7 days; correct-password login on pending → "verify your email"; no takeover-prone overwrite rule | §5.2, §6.4 | Refines D-09, D-11 |
| D-18 | Verification and return intent: verification does not create a session (verify → `ACTIVE` → explicit login); token in URL fragment, submitted by the frontend; no state-changing GET; typed, internal-only intent; same-browser continuation; cross-device lands on Layer 1 home | §6.2, §10 | Refines D-02, D-07 |
| D-19 | Authorization model: `MEMBER` retired; global operator roles STAFF, MENTOR, ADMIN; environment authority in domain records; no generic membership, permission or policy framework; suspend/restore/deactivate ADMIN-only; no self-deactivation in v1; `DISABLED` maps to `DEACTIVATED` via forward migration | §5, §8 | Refines D-11, D-12 |
| D-20 | Legal consent: append-only record of identity, document type, version and accepted timestamp for Terms and Privacy; no IP or user agent; published, identifiable versions on the public site; stable version identifiers; re-acceptance deferred; separate from environment-specific acknowledgements; public registration not launch-ready without the pages | §9 | Refines D-06 |
| D-21 | Breached/common-password protection: local blocklist plus k-anonymity breach check sending minimum information; registration continues if the external service is unavailable; reject contextual passwords (WOLVSTREET, email, full name, obvious variants) | §6.3 | Refines D-08 |
| D-22 | Transactional email architecture: replaceable delivery abstraction for verification, reset and security notifications; transactional provider/API; sender domain under `wolvstreet.com` with SPF/DKIM/DMARC; failures never expose token material; vendor not locked | §6.7 | — |
| D-29 | Password change revokes ALL existing sessions, including the current one, and creates one new session for the browser that made the change; the old token is not preserved | §6.6, §7.3 | Refines D-10 |
| D-35 | Authenticated activity: any request that resolves a valid session for an ACTIVE, email-verified identity, even if authorization then returns 403; genuinely authenticated background polling counts; anonymous, invalid, revoked or expired requests never renew | §7.5 | Refines D-05 |
| D-36 | Role-change serialization: the `UserAccount` row is the anchor for every operation that can invalidate authentication; authentication-affecting role changes lock it, change `UserRole` and revoke sessions in one transaction; ADMIN grant and ADMIN removal both revoke existing sessions and require fresh authentication; no role-session epoch and no RBAC engine | §7.5, §8 | Relates to D-15, D-19 |
| D-37 | Session renewal: `last_seen_at` advances at most once per 5 minutes by a conditional update that can never resurrect a revoked session or extend the absolute lifetime; no write on every request; no token rotation | §7.5 | Refines D-16 |
| D-38 | Session cleanup: asynchronous, bounded batches; rows deleted 30 days after the session was revoked or expired (physical retention up to ~90 + 30 days); authentication correctness never depends on cleanup | §7.5 | — |
| D-39 | Session creation protocol: password verified (Argon2id) before any lock; then one short transaction locks the `UserAccount` row `FOR SHARE`, re-reads it, re-checks ACTIVE, verified email and an unchanged credential hash, inserts the session and commits; never hold a lock during password hashing | §7.5 | Relates to D-36 |
| D-40 | App-origin authentication boundary: only `app.wolvstreet.com` establishes, issues the cookie for, consumes, renews, revokes and clears sessions; cookie `__Host-wolvstreet_session` (`Secure`, `HttpOnly`, `SameSite=Strict`, `Path=/`, no `Domain`); `www.wolvstreet.com` never establishes or consumes sessions; both hosts may route `/api/*` for public-safe functionality — routing availability is not authentication authority | §7.6 | Refines D-02, D-04, D-14 |
| D-41 | Login throttle transaction isolation: attempt counters persisted in an independent short PostgreSQL transaction committed before Argon2id and independently of the outcome; never under the `UserAccount` lock; keyed by trusted client IP + normalised identifier, as keyed digests; no permanent lockout; client IP only through configured trusted proxies; thresholds are configuration | §7.6 | Refines D-09, §11.1 item 8 |
| D-42 | Legacy bcrypt retirement: development-only, no real credentials; bcrypt compatibility removed entirely, no migration path; Argon2id is the only password hashing scheme | §7.6 | Refines D-08; resolves C-04 |
| D-43 | Backend-first authentication cutover: 03B implements the backend protocol (sessions, login, logout, `/auth/me`, renewal, snapshot authorization, Origin/Fetch Metadata, throttling, Argon2id-only, JWT and CORS removal, tests, API docs, deployment requirements); frontend authentication UX is a separate later phase | §7.6 | Relates to D-39 |
| D-44 | Origin + Fetch Metadata boundary: unsafe methods require an `Origin` exactly equal to `APP_ORIGIN` (never `null`); `Sec-Fetch-Site` `same-origin` allowed, `same-site`/`cross-site` refused for the app API, `none` only for safe navigation-style requests; applies to unauthenticated state-changing endpoints (login CSRF); JSON is not the defence; no synchronizer token in v1; enforced before body validation | §7.6 | Settles §11.1 item 5; supersedes §11.2 CSRF guidance |
| D-45 | Pending identity login: correct password on `PENDING_VERIFICATION` → `403 email_verification_required` and no session; unknown, invalid, suspended and deactivated keep the generic failure | §7.6 | Refines D-17 |
| D-46 | Public/application navigation separation: `www` and `app` are freely navigable; navigation is not authentication; the boundary is authenticated API access | §7.6 | Relates to D-02, D-18 |
| D-47 | Transactional email as identity security: verification, password-reset and other security-sensitive emails are part of the identity security subsystem, not a general notification feature, and follow its security, lifecycle, abuse-control and observability requirements | §6.8 | Refines D-22 |
| D-48 | Verification token bounded overlap: the newest token is preferred; a recently issued previous token may stay valid for a bounded overlap period so delayed delivery does not trap a legitimate user; overlap is always bounded, never indefinite; timing set by D-49 | §6.8 | Refines D-07, D-17 |
| D-49 | Verification token timing (initial Layer 1 v1 policy): token lifetime 30 minutes; resend cooldown 60 seconds; previous-token overlap 10 minutes; resend budget governed separately by D-50 | §6.2, §6.8 | Refines D-07, D-48 |
| D-50 | Verification resend abuse control: bounded, layered controls at pending-identity and client/network/infrastructure levels; rolling per-identity budget; 60-second cooldown retained; endpoint protection independent of the identity budget; protects provider capacity and sender/domain reputation; temporary restrictions, no permanent lock; generic responses; automatic recovery as windows expire; compatible with pending-identity cleanup; the budget value is operational configuration, not an architectural invariant | §6.8 | Refines D-17, §11.1 item 8 |
| D-51 | Transactional email failure and delivery semantics: asynchronous delivery via a durable PostgreSQL-backed outbox; identity state, security artifacts and delivery intent committed atomically; provider availability never rolls back committed identity state; background worker retries transient failures with bounded backoff and does not retry permanent failures indefinitely; at-least-once, never claimed exactly-once (provider idempotency may be used); provider details internal only; uses the D-22 abstraction; no Kafka, RabbitMQ, Redis Streams, other distributed messaging, or multi-provider active/active or failover in v1 | §6.8 | Refines D-22; relates to §12.1 |
| D-52.1 | Security email token generation timing: verification and password-reset tokens are generated at asynchronous send time, not in the originating identity transaction; the originating transaction commits identity state + the durable security-email intent; the worker verifies validity, generates the token, stores only its hash, then sends the plaintext through the provider; plaintext is never persisted; token lifetime begins at generation for delivery; no particular worker implementation required | §6.9 | Clarifies D-51 (security artifact no longer committed in the originating transaction) |
| D-52.2 | Security email intent validity: an intent produces an email only if, at send time within the identity serialization transaction, the identity exists, is in the purpose's required state (`PENDING_VERIFICATION` / `ACTIVE`), the intent is not cancelled and its send deadline has not expired; token-invalidating events cancel unsent intents of that purpose in the same transaction; the send-time check is hygiene, token consumption remains the security boundary; at most one unsent intent per `(identity, purpose)`, repeated requests may merge; bounded send deadline set at creation (duration is configuration); recipient resolved from the identity at send time; no mandatory generation/version counters | §6.9 | Refines D-51; relates to D-17, D-36 |
| D-52.3 | Token lifecycle across retries: each provider attempt may generate a fresh token; its hash is committed before the plaintext leaves the process; all tokens of one intent form one issuance and retries never supersede; D-48 overlap applies between separate verification issuances only; bounded by retry limits, token expiry and send deadline; D-48 overlap is not extended to password-reset tokens, which stay governed by D-10 | §6.9 | Refines D-48 (issuance scope); relates to D-10, D-51 |
| D-52.4 | Delivery outcome semantics: "sent" means the provider accepted the submission, the strongest v1 delivery fact; no claim of mailbox delivery, receipt, open or read; delivery outcome never changes identity or authentication state or account status; not exposed in user-facing responses; coarse state may be internal, never tokens, bodies or raw provider responses; terminal states `SENT`, `FAILED`, `CANCELLED`; retry is not terminal; cancelled is not a failure | §6.9 | Refines D-51 |
| D-52.5 | Verification email abuse-budget semantics: the per-pending-identity rolling budget is consumed when a verification-email intent is committed, including registration and registration restart; merged requests, worker retries, provider failures and ambiguous outcomes neither consume nor refund; "successful sends" in D-50 means committed verification-email intents; numeric budget remains configuration; request-level rate limits remain separate | §6.8, §6.9 | Clarifies D-50 |
| D-52.6 | Durable state vs security observability: durable outbox state holds only intent identity, identity reference, purpose, lifecycle state, creation timing, send deadline, retry/attempt and next-attempt scheduling, and coarse terminal failure class; per-attempt diagnostics in secret-free structured logs, no mandatory per-attempt table; never persist or log plaintext tokens, token-bearing URLs, rendered bodies, raw provider responses or unnecessary recipient addresses; recipient resolved from the identity; intents do not outlive a removed identity; no notification analytics; schema and provider message ID storage are implementation | §6.9 | Refines D-51; relates to §11.1 item 15 |
| D-52.7 | Provider callbacks, bounces and complaints DEFERRED for Layer 1 v1: delivery webhooks, bounce and complaint callbacks, WOLVSTREET-side suppression lists, callback endpoints, mailbox-delivery tracking and open/click tracking are not required for authentication correctness; provider dashboards may be used operationally; revisit if sender reputation, support volume or operations justify it | §6.9, §12.1 | Refines D-22 (bounce handling) |
| D-53 | Pending-registration credential binding and credential-proven activation: a `PENDING_VERIFICATION` identity has exactly one candidate credential (its normal Argon2id password hash; never in intents, tokens or delivery state); an accepted registration restart, only while pending, atomically replaces it, invalidates all earlier verification proofs, cancels unsent verification intents and commits a new one, or changes nothing if abuse controls refuse it; restart never resets the 7-day pending cleanup deadline; activation requires both a valid, unconsumed, unexpired verification token and proof of the current candidate credential, never a token alone; password verification outside the identity lock, throttling committed independently, final transition under the identity anchor with re-checks, token consumption and activation atomic; D-48 overlap never crosses a credential replacement; resend is not restart; activation creates no session (normal login follows) | §5.2, §6.2, §6.10 | Refines D-07, D-17, D-18, D-48; relates to D-45, D-50, D-52 |

### 14.1 Revision log

| Revision | Date | Change |
|---|---|---|
| 1 | 2026-10-02 | Initial decision record: D-01 to D-12, open questions §8.1–§8.9, conflicts C-01 to C-12 |
| 2 | 2026-10-02 | Architecture Council review of the Completion Audit: D-13 to D-22 appended; document restructured into §1–§14; earlier open questions marked resolved or deferred (§12.3); conflicts C-13 to C-21 added and C-03, C-07 to C-09, C-12 given a direction; the "Section" column of D-01 to D-12 updated to the new section numbers (decision text unchanged); legacy-flavoured "enrollment lifecycle" wording removed |
| 3 | 2026-10-02 | Phase 03A (server-side sessions, inert): Architecture Council session decisions D-29 and D-35 to D-39 recorded with the Council's numbering; §6.6, §7.3 and §11.1 item 11 follow D-29; §7.5 records the session implementation; §13.1 updated. Council numbers D-23 to D-28 and D-30 to D-34 are not recorded in this document |
| 4 | 2026-10-02 | Phase 03B (browser authentication cutover): Architecture Council decisions D-40 to D-46 recorded; §7.6 added, with the canonical record in [WOLVSTREET_Layer1_Phase03B_Browser_Authentication_Cutover.md](WOLVSTREET_Layer1_Phase03B_Browser_Authentication_Cutover.md); §7.5 marked activated; §11.2 CSRF guidance annotated as settled by D-44; §13.1 rows for authentication, lifetime, logout, hashing, rate limiting, browser API and CORS updated; C-04, C-13, C-14, C-15 and C-18 resolved |
| 5 | 2026-10-06 | Architecture Council transactional security email decisions D-47 to D-51 recorded (documentation only; nothing implemented); §6.8 added; §6.2, §6.7, "How to read", §12.1 and §12.2 annotated where D-49 and D-51 settle earlier implementation-detail or deferred items; D-01 to D-46 unchanged |
| 6 | 2026-10-06 | Architecture Council decision D-52 (D-52.1 to D-52.7, security email intent and token custody) recorded (documentation only; nothing implemented); §6.9 added; §6.8 annotated with the D-50 budget-wording clarification ("committed verification-email intents") and the D-51 originating-transaction clarification; §6.7, §12.1 and §12.2 annotated; D-01 to D-51 rows unchanged |
| 7 | 2026-10-06 | Architecture Council decision D-53 (pending-registration credential binding and credential-proven activation) recorded (documentation only; nothing implemented); §6.10 added; §3.3, §5.2, §5.6, §6.1, §6.2 and §12.2 annotated; §13.1 current-vs-target rows for repeat registration, verification token, verification activation, pending candidate credential and resend updated; C-09 given D-53 direction; C-22 added; D-01 to D-52 rows unchanged |
| 8 | 2026-10-06 | Documentation reconciliation (no decision added or changed): Maturity line, §13.1 introduction and rows (registration endpoint, identity states, password length, breached-password check) and the closing status updated to the implemented state; C-05, C-06, C-19 marked resolved by the credentials foundation, C-07, C-08 resolved in code, C-12 resolved, C-16 partly resolved; D-01 to D-53 unchanged |
| 9 | 2026-10-07 | Implementation-state update for pending-registration lifecycle slice 1 (no decision added or changed): Maturity line, §13.1 summary and rows (registration, repeat registration, consent, verification token, delivery, activation, candidate credential, rate limiting) and the closing status; C-09, C-10, C-22 resolved; later the same day, restart abuse controls, the registration request limit and the activation consent precondition recorded as implemented; D-01 to D-53 unchanged |
| 10 | 2026-10-07 | Implementation-state update for pending-registration lifecycle slice 2 (no decision added or changed): Maturity line, §13.1 summary and rows (verification token, verification delivery) and the closing status; C-20 partly resolved; D-01 to D-53 unchanged |
| 11 | 2026-10-07 | Implementation-state update for pending-registration lifecycle slice 3 (no decision added or changed): resend and D-48 overlap recorded as implemented in the Maturity line, §13.1 summary and rows (verification token, resend, rate limiting) and the closing status; D-01 to D-53 unchanged |
| 12 | 2026-10-08 | Architecture Council ratification recorded as clarifications of D-17 (§5.2) and D-20 (§9), no new decision: D-17 cleanup deletes the legal-consent records of an abandoned, never-activated pending identity with it; consent retention for identities that became `ACTIVE` stays deferred. Implementation-state update for pending-lifecycle slice 4 (pending cleanup) in the Maturity line, §13.1 summary and rows and the closing status; D-01 to D-53 unchanged |
| 13 | 2026-10-08 | Implementation-state update (no decision added or changed): the maintenance entrypoint (Issue #90 task A) that runs D-17 pending cleanup, D-38 session cleanup and login-throttle cleanup recorded in the §13.1 summary and pending-cleanup row; D-01 to D-53 unchanged |
| 14 | 2026-10-08 | Implementation-state update (no decision added or changed): the local SMTP catcher provider for development and test (Issue #90 task B, delivery protocol Q12) recorded in the §13.1 summary, the verification-delivery row and the closing paragraph; C-20 unchanged (no vendor adapter); D-01 to D-53 unchanged |
| 15 | 2026-10-09 | Browser/backend contract settlement (Issue #94; no decision added or changed): §6.2 records the verification link as the frontend route `/auth/verify`, reserves `/auth/reset` and the `/auth/*` frontend namespace; §10 and §12.2 record the D-18 intent representation guidance (one typed, deliberate, short-lived intent per browser); §13.1 gains the browser-contract row and the Maturity line, summary and closing status follow; C-23 (link path) added and resolved; D-01 to D-53 unchanged |
| 16 | 2026-10-09 | Implementation-state reconciliation (Issue #98; documentation only, no decision added or changed). The Maturity line, the §10 representation note, the §13.1 browser-contract row and the §13.1 summary now record the implemented frontend lifecycle (Issue #98 slices A, C, B and D0). The D-18 event-registration destination and end-to-end resumption are recorded as not implemented. Academy OQ-4 is recorded as direction only. |
| 18 | 2026-10-11 | Implementation-state update (Issue #106 Slice D-b; no decision added or changed): the D-18 event-registration destination and end-to-end resumption recorded as implemented in the Maturity line, the §13.1 browser-contract row and summary, and the closing status; the FQ-20 position recorded (contextual account creation, a presentation gate, not a backend boundary). D-01 to D-53 unchanged |
| 19 | 2026-10-12 | Frontend position update (Issue #106; no Layer 1 decision added or changed): FQ-20 reversed by Roshan, so standalone identity creation is allowed (one global identity, no participation implied). It is not yet implemented and needs no backend change. D-01 to D-53 unchanged |
| 20 | 2026-10-12 | Implementation-state update (Issue #106, PRs #123 and #125; documentation only, no decision added or changed): standalone WOLVSTREET ID creation and the F-1 bridge rule recorded as implemented in the §13.1 summary, with the production gate (C-20, C-21). D-01 to D-53 unchanged |
| 17 | 2026-10-10 | Implementation-state reconciliation (Issue #106; documentation only, no decision added or changed). The §13.1 summary and the closing status now record the Academy OQ-4 backend as implemented (Academy spec §9.9, Slices A–C) with no policy version published. The D-18 destination waits for the frontend slice and the wording's review and publication. D-01 to D-53 unchanged. |

### 14.2 Changing this document

- A new decision is added as the next `D-nn` row and in the relevant section.
  This is a living record; the next decision number is **D-54**.
- A change to a locked decision adds a new row that names the decision it
  refines or supersedes. Earlier rows are not rewritten.
- An implementation detail (§12.2) that turns out to expose an architectural
  conflict is brought back to the Architecture Council as a new decision.
- When implementation changes the current state, §13 and
  [identity-and-authentication.md](identity-and-authentication.md) are
  updated together.

---

## Architecture status

**Architecture Status: READY FOR IMPLEMENTATION**

The Layer 1 authentication architecture has completed Architecture Council
review; locked decisions run through D-53. Remaining work is implementation-level unless implementation reveals a
genuine architectural conflict.

Implementation follows the locked decisions in separately scoped tasks. The
identity, credential, session, browser-authentication and password-change
parts are implemented, as is slice 1 of the V2 Pending Identity Lifecycle
(registration, restart, the verification-email intent and credential-bound
verification, including restart's abuse controls and the request-level
registration limit) and slice 2 (the security-email worker, provider
abstraction and send-time tokens, without a vendor adapter) and slice 3
(verification-email resend with the D-48 bounded overlap) and slice 4
(D-17 pending cleanup) and the browser contract surface (Issue #94). The
frontend Layer 1 lifecycle on the application host is implemented (Issue #98
slices A, C, B and D0), and so is the D-18 Academy event-registration
destination with end-to-end return-intent resumption (Issue #106 Slice D-b).

What remains:
- **Publication of the Academy participation policy.** Registration stays
  closed in production until the participant wording is legally reviewed and
  a non-draft version is published (Academy spec §9.9.3).
- **A vendor adapter.** Its selection is deliberately deferred.
- **Password recovery (D-10).**

§13.1 describes the current implementation.
