# WOLVSTREET — Layer 1 Authentication & Identity Architecture

> Status: Working architecture — decisions marked **LOCKED** are adopted; items marked **OPEN** are not decided
> Scope: Internal — Layer 1 only
> Last Updated: 2026-10-02
> Source of Truth: Yes — for the **target** Layer 1 authentication and identity architecture (§4–§6). Not for the current implementation (§7), which [identity-and-authentication.md](identity-and-authentication.md) describes
> Maturity: Target architecture. **Nothing in §4–§6 is implemented** unless §7 says so

**Derives from:** [WOLVSTREET_ARCHITECTURE.md](WOLVSTREET_ARCHITECTURE.md),
[Product Architecture v2 §48.1](WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md#481-public-surface-identity-and-the-portal).
**Related:** [identity-and-authentication.md](identity-and-authentication.md) (current implementation),
[identity-product-participant-boundary.md](identity-product-participant-boundary.md),
[authorization-boundaries.md](authorization-boundaries.md),
[Frontend Design & UX Specification](frontend/02-wolvstreet-frontend-design-and-ux-architecture-v1.md) (§13, §15–§16, FQ-01, FQ-21).

This document records the authentication and identity decisions made in the
Layer 1 architecture discussion. It is a living document: it is extended as
open questions (§8) are decided, and each new decision is added to the
decision history (§11).

It does not authorise implementation. It creates no routes, endpoints,
schemas, migrations or dependencies. Implementation follows in separately
scoped tasks.

---

## 1. Purpose

1. Record the **LOCKED** decisions for how a person obtains, proves and uses
   a WOLVSTREET identity in the Layer 1 participant environment.
2. Keep **OPEN** questions visibly open so that they are not decided by
   default during implementation.
3. Separate the **target architecture** from the **current implementation**,
   which differs from it in several deliberate ways (§7).
4. List conflicts with existing repository documentation rather than
   resolving them silently (§10).

### 1.1 How to read this document

| Marker | Meaning |
|---|---|
| **LOCKED** | Decided in the architecture discussion. Changes only through a new, recorded decision (§11). |
| **OPEN** | Not decided. Implementation must not assume an answer. |
| **OUT OF SCOPE** | Deliberately not addressed here; receives its own architecture when it becomes relevant (§9). |
| **CURRENT** | Describes what exists in the repository today (§7). |

Within a LOCKED decision, a detail that is explicitly left to a later phase is
marked *(detail OPEN, §8.x)*. The direction is locked; the detail is not.

---

## 2. Scope

### 2.1 Strategic context

WOLVSTREET's long-term vision has four layers:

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
foundational documents name Layer 1 differently; see §10, C-01.

### 2.2 In scope

- The single Layer 1 WOLVSTREET identity and its lifecycle.
- The domain and application topology of the authenticated Layer 1
  environment.
- The transition from the public website into the authenticated environment.
- Browser session architecture and session lifetime.
- Registration, email verification, password policy and storage, login,
  password reset and recovery.
- The separation of identity, participation and authorization.

### 2.3 Out of scope

- **Layers 2, 3 and 4.** Desk, WOLVS Intelligence and any future financial
  infrastructure are not operational systems. Their identity and
  authentication architecture is **not** designed here and is not implied by
  anything here. Each will receive its own architecture when that system
  becomes operational.
- Implementation of anything in this document.
- Detailed design of the items in §8.
- Admin/operator console authentication beyond what §6 states as principle
  (see §8.3).

---

## 3. Terminology

| Term | Meaning in this document |
|---|---|
| **Identity** | The single Layer 1 WOLVSTREET record of a person. Answers *who is this person?* |
| **Identity state** | The lifecycle state of an identity (§5.11). Answers *can this identity authenticate?* |
| **Participation** | A relationship between an identity and a Layer 1 environment (Academy participant, Lab member, Floor participant, Mind participant). Answers *which environments is this person associated with?* |
| **Authorization** | The rules deciding which actions an authenticated identity may perform. Answers *what is this person allowed to do?* |
| **Authentication method** | A means of proving control of an identity (in v1: password). A capability attached to the identity, not an identity of its own. |
| **Environment** | One of Academy, Lab, Floor, Mind. |
| **Public website** | `www.wolvstreet.com`. Institutional and unauthenticated. |
| **Layer 1 application** | `app.wolvstreet.com`. The authenticated participant environment. |
| **Session** | Server-managed state representing an authenticated browser, referenced by a cookie. |
| **Session lifetime** | How long a session remains valid without re-authentication (§5.5). |
| **Authentication freshness** | How recently the user proved control of the identity. Distinct from session lifetime; governs re-authentication for sensitive operations. |
| **Return intent** | The destination or action a user was attempting when sent into the Layer 1 application, carried through authentication by a controlled mechanism (§5.3). |
| **Operator** | An authorized WOLVSTREET staff member acting on identities (for example restoring a suspended identity). The operator role model is OPEN (§8.3). |

---

## 4. Core principles (LOCKED)

### 4.1 One person, one Layer 1 identity

```text
One person
   → one Layer 1 WOLVSTREET identity
      → multiple environment relationships
           ├── Academy participant
           ├── Lab member
           ├── Floor participant
           └── Mind participant
```

There is no Academy account, Lab account, Floor account or Mind account.
**Contextual access does not imply contextual identity.** A person reaches
WOLVSTREET through a specific context (an Academy event, a Lab application),
but the identity they create belongs to WOLVSTREET, not to that context. A
user should experience being part of WOLVSTREET, not maintaining separate
environment identities.

### 4.2 Identity, participation and authorization are independent

This is the most important structural rule in this document.

```text
┌────────────────────┬────────────────────────────────────────────┐
│ IDENTITY STATE     │ Can this identity authenticate?            │
├────────────────────┼────────────────────────────────────────────┤
│ PARTICIPATION      │ Which WOLVSTREET environments is this      │
│                    │ person part of?                            │
├────────────────────┼────────────────────────────────────────────┤
│ AUTHORIZATION      │ What actions may this person perform?      │
└────────────────────┴────────────────────────────────────────────┘

        Identity  ≠  Participation  ≠  Authorization
```

Rules:

- Environment participation is **never** encoded in identity state. States
  such as `ACADEMY_ACTIVE`, `LAB_ACTIVE`, `FLOOR_ACTIVE` or `MIND_ACTIVE` are
  prohibited.
- An `ACTIVE` identity implies no participation. An identity with no
  environment relationships is valid.
- Participation does not, by itself, define authorization. The authorization
  model is OPEN (§8.3).

This is consistent with the existing boundary notes
([identity-product-participant-boundary.md](identity-product-participant-boundary.md),
[authorization-boundaries.md](authorization-boundaries.md)), which already
state that identity ≠ product membership ≠ authorisation.

### 4.3 WOLVSTREET owns the identity

Authentication methods are capabilities attached to the identity. Adding a
method (for example a future passkey or external provider) attaches it to the
existing identity; it never creates a second identity.

### 4.4 Minimalism

- Identity creation collects only what identity requires.
- Infrastructure is introduced when a concrete requirement exists, not because
  it sounds institutional.
- Prefer explicit boundaries and simple primitives that can evolve.

---

## 5. Locked decisions

Each subsection maps to a decision in §11.

### 5.1 Domain and application topology (D-02, D-03)

| Host | Role | Status |
|---|---|---|
| `www.wolvstreet.com` | Public institutional website | LOCKED |
| `app.wolvstreet.com` | Authenticated Layer 1 participant application | LOCKED |
| `api.wolvstreet.com` | Possible future API boundary for external clients or future systems | **Not required** for the initial Layer 1 browser architecture |

```text
www.wolvstreet.com                  public, institutional, unauthenticated
        │
        │  contextual entry (§5.3)
        ▼
app.wolvstreet.com                  authenticated Layer 1 environment
        │
        ├── React application
        │
        └── /api/*                  same origin
                │
                │  internal reverse proxy
                ▼
             FastAPI
                │
                ▼
            PostgreSQL
```

Rules:

- Browser API requests go to the **same origin**: `app.wolvstreet.com/api/*`.
- `/api/*` is reverse-proxied internally to FastAPI.
- The browser does **not** depend on a cross-origin `api.wolvstreet.com`.
- No per-environment hosts (`academy.wolvstreet.com`, `lab.wolvstreet.com`,
  `floor.wolvstreet.com`, `mind.wolvstreet.com`) are created for Layer 1
  authentication.

**Reason.** Same-origin API access lets the session cookie stay host-scoped to
`app.wolvstreet.com`. No broad `.wolvstreet.com` cookie is needed, and no
cross-origin credentialed requests are needed.

### 5.2 Unified Layer 1 identity (D-01)

See §4.1. One identity per person across Academy, Lab, Floor and Mind.

### 5.3 Public → authenticated transition (D-02, principle)

Public experiences on `www.wolvstreet.com` can send a user into
`app.wolvstreet.com` carrying contextual intent.

```text
Academy event
  www.wolvstreet.com/academy/events/example
    → Register
    → app.wolvstreet.com
    → authenticate / create identity
    → return to the validated intended destination
    → complete registration

Generic Access
  www.wolvstreet.com/access
    → app.wolvstreet.com
    → authenticate if required
    → Layer 1 home

Lab
  www.wolvstreet.com/lab
    → Apply
    → app.wolvstreet.com
    → authenticate
    → Lab application context
```

Rules:

- The intended destination is carried by a **controlled, validated
  return-intent mechanism**.
- Arbitrary redirect URLs supplied in query parameters are **not** trusted.
- The transition should feel like entering the WOLVSTREET participant
  environment.
- *(detail OPEN, §8.5)* The mechanism itself (allow-list, server-issued
  intent reference, or other) and whether intent survives the email
  verification step.

### 5.4 Session architecture (D-04)

Layer 1 browser authentication uses **server-managed, cookie-based sessions**.

Not used for the initial Layer 1 browser application:

- JWTs stored in `localStorage`;
- JWTs stored in `sessionStorage`;
- browser-managed bearer-token authentication.

Session cookie principles:

| Principle | Value |
|---|---|
| `HttpOnly` | Required |
| `Secure` | Required |
| `SameSite` | Explicitly configured *(value OPEN, §8.4)* |
| Scope | Host-scoped to `app.wolvstreet.com` |
| Sharing | **Not** shared across `.wolvstreet.com` |

Further:

- No refresh-token machinery is required for the initial browser
  architecture.
- Session storage in **PostgreSQL** is acceptable for the initial
  architecture, unless later evidence from the existing system gives a
  compelling reason to use another mechanism.
- Redis is **not** introduced for sophistication. It may be introduced later
  if an actual requirement emerges.
- Future external API or mobile client requirements are addressed separately
  and do not change this decision for the browser.

### 5.5 Session lifetime (D-05)

**Persistent rolling 30-day inactivity session.**

| Behaviour | Rule |
|---|---|
| Browser closed | Does not log the user out |
| Active use | Keeps the session alive |
| 30 days without activity | Session expires |
| Explicit logout | Revokes the session immediately (server-side) |
| Sensitive operations | May require fresh authentication *(which operations, and the freshness window: OPEN, §8.4)* |
| "Remember me" | Not required initially; persistence is the default |
| Refresh tokens | Not required for the initial browser architecture |

**Session lifetime is not authentication freshness.** Normal Layer 1
participation is low-friction for the life of the session. Sensitive actions
may demand recent proof of control regardless of session age.

### 5.6 Registration / identity creation (D-06)

Required at identity creation:

| Field | Required |
|---|---|
| Full name | Yes |
| Email address | Yes |
| Password | Yes |
| Acceptance of the applicable **Terms** version | Yes |
| Acceptance of the applicable **Privacy Policy** version | Yes |

The accepted Terms and Privacy Policy versions are recorded as a
**legal-consent artifact** *(structure OPEN, §8.1)*.

Not collected at identity creation: phone number, username, date of birth,
address, country, profile photo, trading experience, or any other profile
information.

- Phone may be introduced later if a legitimate requirement emerges (for
  example MFA, recovery, or operational communication).
- Username is a future product/profile decision. It is not an authentication
  requirement.

**Principle.** Identity creation is minimal. Information is not collected
because it might become useful someday.

### 5.7 Email verification (D-07)

Primary initial mechanism: **email verification link**. Email OTP is not used
for initial verification.

Verification links are:

- single-use;
- cryptographically random;
- time-limited *(exact expiry OPEN, §8.4 — see §7 for the current 24-hour value)*;
- stored server-side only as a hash;
- protected by controlled resend and rate limiting;
- handled with clear expiry and error states.

Email OTP may be introduced later for password recovery, passwordless
authentication, additional verification or other future flows. It is not part
of v1.

The existing verification-token mechanism (§7) is **not** automatically the
final implementation.

### 5.8 Password policy and storage (D-08)

Policy:

| Rule | Value |
|---|---|
| Minimum length | 12 characters |
| Maximum length | 128 characters |
| Composition rules | None — uppercase/lowercase/number/symbol mixes are **not** required |
| Spaces / passphrases | Allowed |
| Common and known-compromised passwords | Rejected *(source and method OPEN, §8.4)* |
| Silent truncation | **Never** |
| Periodic expiry | None |
| Password managers and browser autofill | Must work |

Storage:

- Hashing algorithm: **Argon2id** *(parameters OPEN, §8.4)*.
- Passwords are never stored in plaintext, reversibly encrypted, or in any
  otherwise recoverable form.
- A pepper is not required initially.

Password reset occurs on user request or suspected compromise, not on a
schedule. Passkeys and MFA are future capabilities (§9).

### 5.9 Login (D-09)

| Aspect | Decision |
|---|---|
| Login identifier | Verified email address |
| Authenticator | Password |
| Precondition | Verified email (identity in `ACTIVE`, §5.11) |
| Result | Server-managed, persistent session with a rolling 30-day inactivity window (§5.4–§5.5) |
| Social / federated login | Not in v1 |
| Magic-link login | Not in v1 |
| Username login | Not provided; usernames are not part of the identity model |

Security behaviour:

- Failed login attempts are rate-limited and progressively throttled
  *(thresholds OPEN, §8.4)*.
- Authentication responses are generic enough to avoid account enumeration.
- CAPTCHA is introduced only when risk or abuse conditions warrant it.

If external providers such as Google or Apple are ever added, they are
authentication methods attached to the existing WOLVSTREET identity (§4.3),
not separate identities.

### 5.10 Password reset and recovery (D-10)

Mechanism: **one-time password-reset link** sent to the registered email
address.

Reset token:

- cryptographically random;
- stored only as a hash;
- single-use;
- approximately **1-hour** expiry;
- rate-limited;
- requested through an endpoint whose responses are generic, to reduce account
  enumeration.

Session effects:

| Event | Effect on sessions | User authenticated afterwards? |
|---|---|---|
| Successful password **reset** | Revokes **all** existing sessions | **No** — fresh authentication required |
| Authenticated password **change** | Invalidates all **other** sessions | Yes — the current session is preserved |

Recovery:

- Email ownership is the primary recovery mechanism in v1.
- If a user loses access to their email, **controlled manual support
  recovery** is required. Its operational policy is **not defined** (§8.6).
- No alternate automatic recovery channel exists or is implied.

### 5.11 Identity states (D-11)

Four states:

1. `PENDING_VERIFICATION`
2. `ACTIVE`
3. `SUSPENDED`
4. `DEACTIVATED`

```text
PENDING_VERIFICATION
        │
        │ email verified
        ▼
      ACTIVE ◄─────────────┐
      /    \               │
     /      \              │ restored
    ▼        ▼             │ (authorized operator)
SUSPENDED  DEACTIVATED     │
    │                      │
    └──────────────────────┘
```

Only the transitions drawn above are decided. Any other transition (for
example `SUSPENDED → DEACTIVATED`, or leaving `DEACTIVATED`) is **not
defined** (§8.2).

**`PENDING_VERIFICATION`** — the identity exists; the email address is not
verified.

- No normal authenticated Layer 1 application access and no normal
  authenticated session.
- Controlled verification-related flows only.
- May request a new verification email; resend is rate-limited.
- Successful email verification transitions the identity to `ACTIVE`.
- Password reset is not part of the pending-verification flow in v1.
- The user can abandon the registration and restart if needed *(mechanism
  OPEN, §8.2)*.
- Principle: an unverified identity is not yet a normal authenticated
  participant identity.

**`ACTIVE`** — the email is verified and the identity may authenticate.

- `ACTIVE` does **not** imply Academy, Lab, Floor or Mind participation.
- An `ACTIVE` identity with no environment relationships is valid:

  ```text
  ACTIVE identity
    Academy: none
    Lab:     none
    Floor:   none
    Mind:    none
  ```

**`SUSPENDED`** — a temporary operational or security restriction.

- Existing sessions are revoked.
- New authentication is blocked.
- The identity remains intact.
- Participation relationships remain unless separately changed.
- Authorized WOLVSTREET operators may restore the identity to `ACTIVE`.

**`DEACTIVATED`** — the identity is closed/inactive and cannot authenticate.

- Deactivation is **not** permanent deletion. Deactivated, deleted, archived
  and anonymized may eventually be separate concepts.
- Data retention and deletion policy is outside this architecture decision
  (§8.7).

### 5.12 Separation of concerns (D-12)

See §4.2. Identity state, participation and authorization are three
independent dimensions and are never collapsed into one another.

---

## 6. Security principles

These summarise the locked decisions; they add no new requirement.

1. **No browser-readable credentials.** The session secret lives in an
   `HttpOnly`, `Secure`, host-scoped cookie; no token is held in script-
   accessible storage (§5.4).
2. **Narrow cookie scope.** The cookie is scoped to `app.wolvstreet.com` only;
   the public website and any other subdomain never receive it (§5.1).
3. **Server-side revocation.** Logout, suspension and password reset take
   effect on the server, immediately (§5.5, §5.10, §5.11).
4. **Secrets stored as hashes.** Verification and reset tokens are random,
   single-use, time-limited, and stored only as hashes. Passwords are stored
   only as Argon2id hashes (§5.7, §5.8, §5.10).
5. **No account enumeration.** Registration, login and reset-request responses
   do not reveal whether an address has an identity (§5.9, §5.10).
6. **Throttling before friction.** Rate limiting and progressive throttling
   come first; CAPTCHA only when risk warrants it (§5.9).
7. **Validated return intent.** No open redirects from query parameters
   (§5.3).
8. **Verified email before participation.** An unverified identity has no
   normal authenticated session (§5.11).
9. **Fresh authentication for sensitive operations,** independent of session
   age (§5.5).
10. **Minimal data.** Collect only what identity requires (§5.6).

---

## 7. Current implementation vs target architecture

**CURRENT** describes the repository on `dev` at `476aadc` (2026-10-02), as
recorded in [identity-and-authentication.md](identity-and-authentication.md)
and verified against `backend/app`. It is **not** the target architecture.
The target intentionally moves browser authentication from stateless bearer
JWTs to server-managed cookie sessions.

| Area | Current implementation | Target (this document) |
|---|---|---|
| Registration endpoint | `POST /api/v1/auth/register` | To be defined in implementation |
| State after registration | `status = ACTIVE`, unverified (`email_verified_at` NULL), `MEMBER` role granted | `PENDING_VERIFICATION`; role/authorization model OPEN (§8.3) |
| Identity states | `ACTIVE` / `DISABLED`, with email verification as a separate field | `PENDING_VERIFICATION` / `ACTIVE` / `SUSPENDED` / `DEACTIVATED` |
| Terms / Privacy acceptance | Not captured (request accepts only email, password, full name) | Required; versions recorded as a consent artifact |
| Verification token | Generated; `secrets.token_urlsafe(32)`; SHA-256 hash stored; ~24-hour expiry; single-use | Link-based; hashed, single-use, time-limited, rate-limited resend |
| Verification delivery | **Not implemented** (no email provider; token discarded by the route) | Email link (provider OPEN, §8.6) |
| Resend verification | Not implemented | Rate-limited resend |
| Login precondition | Active **and** verified email | Verified email (`ACTIVE`) |
| Authentication mechanism | Stateless HS256 JWT bearer token (`sub`, `exp`) | Server-managed cookie session |
| Token / session lifetime | ~12 hours (`ACCESS_TOKEN_EXPIRE_MINUTES` default 720) | Rolling 30-day inactivity |
| Refresh tokens | None | None required |
| Cookies | None | `HttpOnly`, `Secure`, `SameSite`, host-scoped |
| Logout / revocation | Not implemented (client discards token) | Immediate server-side revocation |
| Password hashing | bcrypt | Argon2id |
| Password length | ≥ 12 characters, ≤ 72 UTF-8 bytes (bcrypt limit; refused, not truncated) | 12–128 characters, never truncated |
| Compromised-password screening | Not implemented | Required |
| Password reset | Not implemented | One-time link, ~1-hour expiry |
| Rate limiting / throttling | Not implemented | Required for login, resend and reset |

Consequences today:

- Self-registered users **cannot complete** the verification and login
  journey, because verification email delivery does not exist.
- The public Access page truthfully states that participant sign-in is not
  yet open (`frontend/src/content/access.js`).

No part of the current implementation is changed by this document.

---

## 8. Open questions

None of these is decided. Implementation must not assume an answer.

### 8.1 Identity / profile vs participation data — OPEN

Which fields belong on the core identity record and which on Academy, Lab,
Floor or Mind participation records. Includes the structure of the
legal-consent artifact (§5.6) and where future profile fields (username,
phone) would live.

### 8.2 Identity lifecycle details — OPEN

- Transitions not drawn in §5.11 (for example `SUSPENDED → DEACTIVATED`,
  whether `DEACTIVATED` can ever be left, and by whom).
- Who may deactivate an identity (the user, an operator, or both).
- How an abandoned `PENDING_VERIFICATION` registration is restarted, and what
  happens when someone registers again with that address (see §10, C-09).
- How existing `ACTIVE` / `DISABLED` identities map onto the four target
  states (see §10, C-07).

### 8.3 Participation / membership and authorization models — OPEN

Participation: membership records, enrollment lifecycle, environment-specific
statuses, roles inside each environment, relationship history.

Authorization: RBAC structure, permissions, admin/operator roles,
environment-specific authorization, and whether any role is granted at
identity creation (currently `MEMBER` is; §7). Includes how operators
authenticate and which operators may suspend or restore identities.

### 8.4 Session and credential implementation details — OPEN

The direction (§5.4–§5.10) is locked. Not yet specified:

- exact session table structure;
- session ID generation;
- session rotation policy (for example on login or privilege change);
- revocation representation;
- idle-timeout implementation;
- CSRF mechanism;
- exact cookie attributes (including the `SameSite` value and cookie name);
- which operations count as sensitive, and the re-authentication freshness
  window;
- login throttling thresholds and resend/reset rate limits;
- Argon2id parameters;
- the source and method for rejecting common and compromised passwords;
- the email-verification link expiry.

### 8.5 Return-intent mechanism — OPEN

How the validated destination is represented and validated (§5.3), and whether
intent is carried through email verification. The latter is also open as
FQ-21 in the Frontend Design & UX Specification; whether verification signs
the user in is not decided.

### 8.6 Email delivery and manual recovery — OPEN

- Email provider, templates, sending infrastructure, bounce handling,
  sender domain.
- The operational policy for controlled manual support recovery when a user
  has lost access to their email (§5.10).

### 8.7 Account deletion and data retention — OPEN

Deactivation is defined (§5.11). Deletion, archival, anonymization and
retention policies are not.

### 8.8 MFA and passkeys — future capability

Not designed. If added, they attach to the existing identity (§4.3).

### 8.9 External identity providers — future capability

Not designed. If added (for example Google or Apple), they attach to the
existing identity as authentication methods (§4.3, §5.9).

---

## 9. Future considerations (OUT OF SCOPE)

| Topic | Position |
|---|---|
| `api.wolvstreet.com` | May become useful for external clients or future systems. Not part of the initial browser architecture. |
| Mobile / external API clients | Token or session needs are addressed separately when a concrete client exists. |
| Redis or other session stores | Only if an actual requirement emerges. |
| Refresh tokens | Only if a future non-browser client requires them. |
| Email OTP | Possible later for recovery, passwordless authentication or additional verification. |
| Magic-link login | Not in v1. |
| Phone number | Only with a legitimate requirement (MFA, recovery, operational communication). |
| Username | A future product/profile decision. |
| Layer 2 (Desk), Layer 3 (Intelligence), Layer 4 (financial infrastructure) | Each receives its own identity and authentication architecture when it becomes operational. Nothing here extends to them. |

---

## 10. Conflicts and ambiguities with existing documentation

Found while preparing this document. **None has been resolved here.** No
other document was edited.

| # | Topic | This document | Existing documentation | Resolution needed |
|---|---|---|---|---|
| C-01 | Name of Layer 1 | "Layer 1 — Participation" (as decided in discussion) | [WOLVSTREET_ARCHITECTURE.md](WOLVSTREET_ARCHITECTURE.md) §2, §3.1 and §10 name it the **Development** layer and state that "Development" *replaces* "Participation" from the archived Long-Term Ecosystem Vision | Confirm the canonical name; correct whichever document is wrong |
| C-02 | Name of Layer 4 | "Financial Infrastructure — Future WOLVSTREET Network / …" | WOLVSTREET_ARCHITECTURE.md §3.4 and §10 use **Future Financial Network** and call "WOLVSTREET Network" an earlier name | Confirm terminology (naming only; Layer 4 is out of scope) |
| C-03 | Authenticated environment location | LOCKED: `app.wolvstreet.com`, same-origin `/api/*` | [Product Architecture v2](WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md) §48.1 and PD-8, WOLVSTREET_ARCHITECTURE.md §9.3, and the Frontend Design & UX Specification FQ-01 / §16.4 list the Portal location as **open** | Under the documentation hierarchy (Vision §12), adopt the decision into Product Architecture v2 §48.1 / PD-8 and close FQ-01. Also confirm that `app.wolvstreet.com` is the conceptual "Portal" those documents describe — this document does not assume it |
| C-04 | Password hashing | Argon2id | [identity-and-authentication.md](identity-and-authentication.md) and `backend/app/core/security.py`: bcrypt | Implementation change in a later task; update the technical note then |
| C-05 | Maximum password length | 128 characters | identity-and-authentication.md: at most 72 UTF-8 bytes (bcrypt limit) | Follows from C-04 |
| C-06 | Compromised-password screening | Required | identity-and-authentication.md: "Breached-password screening … is not part of the policy" | Update the technical note when implemented |
| C-07 | Identity states | Four states including `PENDING_VERIFICATION` | identity-and-authentication.md: `ACTIVE` / `DISABLED`, and explicitly "Email verification is a separate identity fact, **not** an account status". The Academy specification also describes identity as `ACTIVE / DISABLED`. The mapping of `DISABLED` to `SUSPENDED` or `DEACTIVATED` is undefined | Decide the mapping (§8.2); the current note describes current state and is not wrong as such, but its design rule conflicts with the target |
| C-08 | Role at registration | Not decided (§8.3) | identity-and-authentication.md: registration grants `MEMBER` and prescribes `MEMBER` for onboarding | Decide in the authorization model |
| C-09 | Restarting an abandoned registration | User can abandon and restart (§5.11) | identity-and-authentication.md: a repeat registration for an existing address issues no token and modifies nothing; an address "squatted" by an unverified registration cannot be reclaimed through the API | Decide the mechanism (§8.2) |
| C-10 | Terms / Privacy acceptance | Required at registration | Current `POST /auth/register` accepts only email, password and full name and rejects unknown fields | Implementation change in a later task |
| C-11 | Stale frontend references | — | identity-and-authentication.md refers to `frontend/src/auth/adminSession.js`; the Frontend Design & UX Specification (§2, §16.4) states that the frontend stores the bearer token in `localStorage` and has an admin `/login`. A search of the current `frontend/src` found no auth module, token storage or login code | Correct those documents in a separate task |
| C-12 | Admin registration of unverified identities | Unverified identities have no normal authenticated access (§5.11) | identity-and-authentication.md notes that Academy admin "register on behalf" checks only `is_active`, left open as an Academy decision | Remains open; relevant once `PENDING_VERIFICATION` exists |

Consistent with existing documentation (no conflict): one identity across the
ecosystem; no per-product accounts; no generic `ProductMembership` table;
identity ≠ participation ≠ authorization; contextual, intent-driven
authentication with no global `Sign Up | Log In`; login requires a verified
email; generic responses against enumeration; no password composition rules.

---

## 11. Decision history

Numbering is this document's own. It preserves the conceptual order of the
architecture discussion. All entries were recorded on 2026-10-02.

| # | Decision | Section |
|---|---|---|
| D-01 | Unified Layer 1 WOLVSTREET identity: one person → one identity → multiple environment relationships | §4.1, §5.2 |
| D-02 | Authenticated Layer 1 application at `app.wolvstreet.com`; public website at `www.wolvstreet.com`; contextual, validated entry from public to authenticated | §5.1, §5.3 |
| D-03 | Same-origin `/api/*` reverse-proxied to FastAPI; no cross-origin `api.wolvstreet.com` dependency for the browser | §5.1 |
| D-04 | Server-managed cookie sessions (`HttpOnly`, `Secure`, explicit `SameSite`, host-scoped); no browser-stored JWTs; PostgreSQL-backed sessions acceptable; no Redis by default | §5.4 |
| D-05 | Persistent rolling 30-day inactivity session; immediate revocation on logout; re-authentication for sensitive operations | §5.5 |
| D-06 | Minimal identity registration: full name, email, password, Terms and Privacy versions accepted and recorded | §5.6 |
| D-07 | Email verification by single-use, hashed, time-limited link | §5.7 |
| D-08 | Password policy 12–128 characters, no composition rules, compromised passwords rejected, no truncation, no expiry; Argon2id storage | §5.8 |
| D-09 | Login with verified email + password; no social, federated or magic-link login in v1; throttling and anti-enumeration | §5.9 |
| D-10 | Recovery by one-time reset link (~1 hour); reset revokes all sessions and does not sign in; password change preserves only the current session | §5.10 |
| D-11 | Four-state identity lifecycle: `PENDING_VERIFICATION`, `ACTIVE`, `SUSPENDED`, `DEACTIVATED` | §5.11 |
| D-12 | Identity state, participation and authorization are independent dimensions | §4.2, §5.12 |

### 11.1 Changing this document

- A new decision is added as the next `D-nn` row and in the relevant section.
- An open question moves to a locked decision only through an explicit,
  recorded decision; it is then removed from §8.
- A change to a locked decision adds a new `D-nn` row that names the decision
  it supersedes. Earlier rows are not rewritten.
- When implementation changes the current state, §7 and
  [identity-and-authentication.md](identity-and-authentication.md) are
  updated together.
