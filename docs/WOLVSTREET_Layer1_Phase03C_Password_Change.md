# WOLVSTREET — Layer 1 Phase 03C: Authenticated Password Change

> Status: **IMPLEMENTED** on `task/phase2-03c-password-change`. No new architecture decision; implements D-10 as refined by D-29, on D-36/D-39, with the D-41 throttle pattern
> Scope: Internal — Layer 1 backend only
> Last Updated: 2026-10-06
> Source of Truth: Yes — the canonical record of the Phase 03C implementation
> Parent: [WOLVSTREET_Layer1_Authentication_Identity_Architecture.md](WOLVSTREET_Layer1_Authentication_Identity_Architecture.md) (§6.6, §7.3, §7.5); protocol base: [Phase 03B record](WOLVSTREET_Layer1_Phase03B_Browser_Authentication_Cutover.md)

---

## 1. Scope

**In scope:** an `ACTIVE`, verified identity with a valid session changes its
password by presenting the current one; every session is revoked and exactly
one new session is issued to the changing browser (D-29).

**Not in scope** (unchanged): password reset, reset tokens, transactional or
security email, intents/outbox, verification resend, pending-registration
credential binding and every other email-verification behaviour; MFA,
passkeys, social login; session-management or any frontend UI.

## 2. API

```text
POST /api/v1/auth/change-password   (session cookie; Origin/Fetch Metadata guard, D-44)
{ "current_password": str (1–1024), "new_password": str (1–256) }   unknown fields refused

204  empty body + Set-Cookie __Host-wolvstreet_session=<new token> (after commit)
401  "Authentication required." — no valid session; or the session ended / the identity
     changed while the change was in progress (nothing changed)
403  {"code": "current_password_incorrect"} · {"code": "request_origin_rejected"}
422  request shape; or the new password fails the policy (message from the credential policy)
429  {"code": "password_change_throttled"} + Retry-After
```

*(Since Issue #94 (2026-10-09) every error body above that is a plain string is a
coded `{"detail": {"code", "message"}}` body, and validation errors no longer echo
input; the current contract is the *Browser error contract* in
[identity-and-authentication.md](identity-and-authentication.md).)*

`Cache-Control: no-store` as for every `/auth/` response. No 401 clears the
cookie. No hash, token or digest is ever returned.

## 3. Flow

```text
current_session (valid session, ACTIVE, verified; app host only)       401
  → TRANSACTION 1: count the current-password check (per identity) ─► COMMIT
  → over the limit?                                                     429
  → read identity, END the read transaction
  → Argon2id verification of the current password — no transaction, no lock
      not ACTIVE / unverified                                           401
      wrong                                                             403 current_password_incorrect
  → assess_new_password (NFKC, 12–128, context, blocklist, breach check) 422
  → hash_new_password (Argon2id) — no transaction, no lock
  → TRANSACTION 2 (serialization anchor, D-36):
      lock_identity: UserAccount FOR UPDATE, fresh read
      re-check ACTIVE, verified, credential = the one verified,
               email and name = those the new password was screened against   else 401
      revoke the changing session (must still be unrevoked)                     else 401
      revoke_all_sessions(PASSWORD_CHANGE)
      store the new credential
      create_session (FOR SHARE re-check against the new credential) ─► COMMIT
  → Set-Cookie (only now)                                               204
```

- **Policy reuse.** The new password goes through the existing
  `assess_new_password`; nothing is re-implemented. Breach screening stays
  fail-open (D-21).
- **No lock during hashing or I/O.** Verifying the current password, the
  breached-password lookup and hashing the new password all run before the
  lock (D-39's rule for session creation applied here). The anchored
  transaction then re-checks everything they depended on, so the result is
  the same as validating under the lock.
- **Session outcome (D-29).** The changing browser's old session is not
  preserved: it is revoked with the others, and the new session gets a fresh
  normal lifetime (90-day absolute, idle timeout by current roles).
- **Unchanged:** identity state, roles, participation, email verification,
  email and name. The credential is the only identity column written
  (`updated_at` follows).

## 4. Current-password throttle

The D-41 pattern, reused rather than redesigned (`app/services/login_throttle.py`):

- One fixed-window counter **per identity**, in the existing `login_throttle`
  table under its own key namespace (`password-change`, `identity`, user id),
  named by HMAC-SHA256 under `LOGIN_THROTTLE_SECRET`. No migration.
- Counted by an atomic upsert in an independent short transaction committed
  **before** Argon2id, never under the identity lock; a failed verification
  or a failed/rolled-back change cannot undo it, and it cannot roll back the
  change.
- Default `PASSWORD_CHANGE_THROTTLE_MAX_ATTEMPTS = 5` per
  `LOGIN_THROTTLE_WINDOW_SECONDS` (15 min); all attempts count, successful
  ones too. Over the limit is 429 before any verification.
- Per identity, across all its sessions: a stolen session (or many) is not an
  unthrottled password oracle. Only a holder of a valid session for that
  identity can count against it, and windows end — no permanent lockout.
- Cleanup: the existing `delete_stale_login_throttles`.

## 5. Accepted concurrency behaviour

Tested against PostgreSQL in `tests/test_postgres_password_change.py`:

- **Change vs login (session creation).** A login whose `FOR SHARE` re-read
  waits behind an in-flight change sees a different credential and is refused
  (401). A change waiting behind an in-flight login revokes the session the
  login created. Either way exactly one session survives.
- **Change vs change.** The second change verified the old credential; after
  the first commits, its re-check refuses it (401). One credential, one
  session.
- **Change vs another session's request.** A request resolved before the
  change committed is ordered before it; its renewal waits, writes nothing;
  the next request is 401.
- **Change vs logout of the changing session.** The logout wins if it
  commits first (401, nothing changed); the two serialise on the session
  row (service-level test in `test_password_change.py`).
- **Throttle and verification never wait** for the identity lock; concurrent
  checks never lose a count and exactly the limit gets through.

## 6. Implementation

| Area | Where |
|---|---|
| Route | `app/api/routes/auth.py` (`change_password`) |
| Request schema | `app/schemas/auth.py` (`PasswordChangeRequest`) |
| Service | `app/services/identity.py` (`prepare_password_change`, `apply_password_change`, `CurrentPasswordIncorrect`, `PasswordChangeRefused`) |
| Credential boundary | `app/services/credentials/__init__.py` (`hash_new_password`, `store_new_password`) |
| Throttle | `app/services/login_throttle.py` (`record_password_change_attempt`, `password_change_throttle_key`) |
| Setting | `PASSWORD_CHANGE_THROTTLE_MAX_ATTEMPTS` (`app/core/config.py`, default 5) |
| Cookie issuance | Now login **and** password change (`test_auth.py` pins both call sites) |

## 7. Tests

| Area | Tests |
|---|---|
| Happy path, D-29 outcome, fresh lifetime, nothing else changed, other identities untouched | `test_password_change.py` |
| Unauthenticated, revoked, suspended/deactivated/pending, wrong current password, malformed bodies, cross-site | `test_password_change.py` |
| Policy: short, long, common, trivial, contextual, breached, breach service down, bounds, NFKC | `test_password_change.py` |
| Throttle: limit, before Argon2id, per identity across sessions, window end, keyed digest, survives a rolled-back change | `test_password_change.py` |
| Anchor re-checks (logout, concurrent change, suspension after verification) | `test_password_change.py` |
| PostgreSQL races (§5) | `test_postgres_password_change.py` |
| Route inventory, cookie call sites | `test_identity_auth.py`, `test_auth.py` |

## 8. Conflicts

None with D-01 to D-52. Password reset remains blocked by C-20 (no email
delivery) and is deferred to the security-email phase.
