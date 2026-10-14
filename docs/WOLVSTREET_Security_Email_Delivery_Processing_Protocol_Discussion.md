# WOLVSTREET — Security Email Delivery: Processing Protocol

**Status:** AGREED PROTOCOL BASELINE (council convergence pass, PR #85, 2026-10-07) — the basis for a separately scoped slice 2 implementation task. Not a decision record: it creates no decision and is subordinate to D-51/D-52/D-53. §14 is the agreed protocol; §15 records how each question was resolved; §16 lists follow-ups outside this PR, §17 what is not decided. Sections 0–13 are kept as the reasoning record.
**Implementation:** P-1 to P-15 are implemented by pending-lifecycle slice 2 (`backend/app/services/security_email_worker.py`, `security_email_delivery.py`; revision `5c8e2a7d4f19`). Slice 3 implements what P-15 deferred to resend: the resend endpoint and the D-48 overlap at materialisation, keyed on `intent_id` as agreed in §7.4, §7.5 and Q4 (F-3); a resend that meets a due intent past its deadline or attempt limit finishes it by the same P-12 rule and classification as T1 before replacing it. Not implemented: a vendor adapter (D-22); the optional breaker and alerting (§10.2); token pruning (Q7); pending cleanup.
**Baseline:** `dev` at `4cbbc74` (merge of PR #84, pending-registration lifecycle slice 1). Alembic head `fbf22b5d1b4c`.
**Governed by:** D-22, D-47 to D-53 ([Layer 1 Architecture](WOLVSTREET_Layer1_Authentication_Identity_Architecture.md) §6.7–§6.10). This document creates no decision (no D-54) and does not reinterpret D-51, D-52 or D-53. Where it proposes a reading of their text, it says so and lists the point in §15.

> **Purpose.** Before slice 2 (worker, provider abstraction, send-time
> tokens) is built, settle the *processing protocol*: how an intent, an
> issuance, a token and a provider attempt relate, and what happens under
> concurrency, crashes, ambiguous provider outcomes, cancellation and
> deadlines. Review has converged: where §0–§13 say "recommended",
> "proposed" or "lean", §14 and §15 record the agreed outcome.

---

## 0. The headline challenge (read this first)

The task brief frames the target model as:

```text
SecurityEmailIntent → one issuance → ONE token → many delivery attempts      (wanted)
SecurityEmailIntent → token #1 → token #2 → token #3                         (said to violate D-52.3)
```

**I think the second model is not a violation of D-52.3. The locked text
explicitly permits it.** D-52.3 (§6.9) says, verbatim in substance:

- "Each provider attempt **may generate a fresh token**."
- "All tokens generated while processing the same intent form **one issuance**."
- "Retries of the same intent do not cause token supersession."
- The worked example is `Token A → provider attempt ambiguous → retry → Token B`,
  and "Token A does not become invalid merely because Token B was generated."

So D-52.3 defines the issuance as **the set of tokens of one intent**, not as
one token. What D-52.3 forbids is not "several tokens per intent"; it forbids
**treating a later token of the same intent as a new issuance** — i.e. letting
it supersede, shorten (D-48 overlap), consume budget (D-52.5) or otherwise
behave as a resend.

This matters because it dissolves the hardest crash case in the brief:

> worker generates token → commits hash → crashes before the provider call →
> plaintext is gone. How is the same issuance retried?

Answer under the locked text: **the retry generates Token B for the same
intent.** Token A's row is harmless (nobody holds its plaintext; it expires in
30 minutes and is deleted by restart/verification like any other unconsumed
token). Token B is part of the same issuance because it carries the same
`intent_id`. Nothing needs to be recovered, encrypted or derived.

The "one token per intent" model, by contrast, *cannot* survive that crash
without one of: persisting recoverable token material (§12 D5, excluded by
D-52.6 and by "Not part of D-52: token encryption or key-management
architecture"), deterministic derivation from a server key (§12 D4, also
key-management architecture), or abandoning the intent and creating a new one
(which *is* a new issuance and burns abuse budget — the exact thing D-52.3
and D-52.5 forbid). The stricter model is therefore not safer; it is the one
that is forced into violating D-52.

**The real invariant to protect is therefore:**

> **I-ISS.** *Issuance identity is `intent_id`.* Every rule that distinguishes
> "earlier vs later issuance" (D-48 supersession/overlap, D-52.5 budget,
> resend cooldown) must be keyed on the intent, **never** on token
> `created_at` order or token count.

The current schema already encodes this (`email_verification_token.intent_id
NOT NULL`, §5). The risk is not the schema; it is a *future* D-48 overlap
implementation written as "newest token wins" — which would make Token B
shorten Token A and silently turn a retry into a supersession (§7.4).

If reviewers believe the intended meaning of D-52.3 was "one token per
intent", that is a change to a locked decision and needs an explicit
council decision; this document does not assume it (§15 Q1).

---

## 1. Scope

In scope: the processing protocol of a `security_email_intent` with purpose
`EMAIL_VERIFICATION`, from `PENDING` to a terminal state — claim, validity
re-check, token issuance, provider submission, outcome recording, retry,
crash recovery, and races with registration, restart, verification and
deletion. Password reset (D-10) shares D-52.1/.2/.4/.6 but does not share
D-48 overlap; it is referenced only where the protocol must not preclude it.
*(Implementation note, G-2A / Issue #136: the worker now also processes
`PASSWORD_RESET` intents with this same protocol, P-1 to P-15 unchanged;
only the send-time validity rule, token table and lifetime, message and the
rule for earlier issuances differ — see
`app/services/security_email_worker.py`.)*

Out of scope (§17): implementation, provider selection, resend endpoint,
D-48 overlap implementation, pending cleanup, templates, numeric settings.

## 2. Current implementation facts (from the repository, not from the brief)

| Fact | Where |
|---|---|
| `security_email_intent`: `id, user_id, purpose, state, created_at, send_deadline, attempt_count, next_attempt_at, finished_at, failure_class` | `backend/app/models/identity.py` `SecurityEmailIntent`; migration `fbf22b5d1b4c` |
| `state ∈ {PENDING, SENT, FAILED, CANCELLED}`; `PENDING` is the only unsent state | `ck_security_email_intent_state`, `SecurityEmailIntentState` |
| Lifecycle CHECK: `PENDING ⇔ finished_at IS NULL ⇔ next_attempt_at IS NOT NULL`; `FAILED ⇔ failure_class IS NOT NULL` | `ck_security_email_intent_lifecycle` |
| `failure_class ∈ {PERMANENT, RETRIES_EXHAUSTED}`; enum comment for `RETRIES_EXHAUSTED`: "transient failures until the retry limit **or deadline**" | `SecurityEmailFailureClass` |
| At most one `PENDING` intent per `(user_id, purpose)` | partial unique index `uq_security_email_intent_unsent` |
| Intent rows cascade-delete with the identity | `fk_security_email_intent_user_id_useraccount ON DELETE CASCADE` |
| `create_intent` sets `next_attempt_at = created_at` (immediately due), `send_deadline = now + SECURITY_EMAIL_SEND_DEADLINE_SECONDS` (default 3600 s) | `backend/app/services/security_email.py` |
| `cancel_unsent_intents` is a set-based `UPDATE … WHERE state='PENDING'` → `CANCELLED`, `next_attempt_at=NULL` | same |
| `email_verification_token`: `id, user_id, intent_id (NOT NULL, FK CASCADE), token_hash (unique, SHA-256 hex), created_at, expires_at, consumed_at` | `EmailVerificationToken` |
| No CHECK that `token_hash` is 64 lowercase hex (unlike `auth_session.token_hash`) | observation only, not proposed here |
| Restart: under `UserAccount … FOR UPDATE`, checks budget/cooldown, **deletes all unconsumed tokens of the identity**, cancels unsent verification intents, replaces credential, records consent, creates a new intent | `apply_registration`, `_invalidate_verification_proofs` |
| Verification: token lookup by digest → `rollback` → Argon2id → `lock_identity` → re-check state/credential/consent → token `FOR UPDATE` re-check → consume → delete other unconsumed tokens + cancel unsent intents → `ACTIVE` | `prepare_email_verification`, `apply_email_verification` |
| Verification accepts **any** unconsumed, unexpired token of the identity; there is no D-48 overlap logic yet (no resend exists, and restart deletes old tokens) | `apply_email_verification` |
| Lock order everywhere today: **identity row first** (`lock_identity` / `SELECT useraccount … FOR UPDATE`), then intent/token rows | `auth_sessions.lock_identity`, `apply_registration`, `apply_email_verification` |
| No worker, no provider abstraction, no token generation path, no token-lifetime setting (the 30-minute D-49 value is not yet in config) | — |
| No index on `next_attempt_at` | migration `fbf22b5d1b4c` |
| Pre-D-53 pending identities have no intent and no tokens (migration deleted tokens, created no synthetic intents) | migration docstring |

## 3. Definitions

| Term | Proposed definition | Durable representation |
|---|---|---|
| **Intent** | A committed decision that one security email of a purpose is owed to one identity. Created only by an originating transaction (registration, restart, later resend). | One `security_email_intent` row |
| **Issuance** | The collection of token material generated while processing one intent (D-52.3). A distinct concept from the intent (the obligation), in a 1:1 identity relationship with it: **an issuance is identified by its `SecurityEmailIntent.id`; all verification tokens generated while processing that intent belong to the same issuance** (wording from council review, PR #85). An intent terminated with zero attempts has an empty issuance. Deleting tokens shrinks the issuance's token set but never changes its identity. | Implicit: `email_verification_token WHERE intent_id = X` |
| **Issuance decided** | The intent commit. Budget is consumed here (D-52.5). | `security_email_intent.created_at` |
| **Issuance materialised** | The first commit of a token hash for the intent. See §7.5 and §15 Q4 for which of these "established" should mean. | `MIN(token.created_at)` for the intent (not durable under purging; §7.5) |
| **Token** | One random 256-bit secret generated by the worker for one provider attempt; only its SHA-256 digest is stored, committed **before** the plaintext leaves the process (D-52.3). | One `email_verification_token` row |
| **Provider attempt** | One worker pass that (a) claims a due intent, (b) re-checks validity, (c) commits a token hash, (d) submits to the provider, (e) records the outcome. Exactly one token per attempt. | `attempt_count` increment; no per-attempt row (D-52.6) |
| **Retry** | A further provider attempt of the **same intent** after a retryable, ambiguous or crashed attempt. Same issuance; no budget; no supersession. | Same intent row, `attempt_count + 1` |
| **Resend** | A user request that commits a **new intent** (when no eligible unsent intent exists to merge into, D-52.2), hence a new issuance; subject to D-49 cooldown and D-50/D-52.5 budget; D-48 overlap applies between it and earlier issuances; candidate credential unchanged (D-53). | New intent row |
| **Registration restart** | Replaces the candidate credential, deletes all unconsumed tokens, cancels unsent intents and commits a new intent (D-53). New issuance; **no overlap** with earlier issuances, because proofs never cross a credential replacement. | Implemented in slice 1 |

Note the asymmetry that falls out: *retry* and *resend* both produce new
tokens; the only thing that distinguishes them is whether `intent_id`
changes. That is why I-ISS (§0) is the central invariant.

## 4. Required invariants

| # | Invariant | Source |
|---|---|---|
| I-1 | Identity state + intent commit atomically; delivery never rolls back identity state | D-51, D-52.1 (implemented) |
| I-2 | A token's hash is committed before its plaintext leaves the process | D-52.3 |
| I-3 | Plaintext tokens, token URLs, bodies, raw provider responses and recipient addresses are never persisted or logged | D-22, D-52.6 |
| I-4 | A provider submission is attempted only if, in the identity-serialised transaction that committed that attempt's token, the identity exists, is in the purpose's required state, the intent is `PENDING`, and the send deadline has not passed | D-52.2 |
| I-ISS | Issuance identity is `intent_id`; tokens of one intent never supersede or shorten each other | D-52.3 |
| I-5 | A terminal intent state is never changed again (first terminal write wins) | D-52.4 (proposed reading; §15 Q6) |
| I-6 | Every issuance is bounded: attempts ≤ retry limit, attempts start only before `send_deadline`, each token expires 30 min after generation | D-52.3, D-49 |
| I-7 | Worker activity never consumes or refunds budget | D-52.5 |
| I-8 | Lock order: identity row before intent row before token rows; no network I/O while any of them is held | existing code pattern (D-36, D-39/D-41 spirit) |
| I-9 | The worker never makes a token *more* valid than consumption allows; the security boundary stays at consumption (two proofs, D-53) | D-52.2, D-53 |

I-8 is not written as a locked rule anywhere; it is what the current code
does and what makes the races in §9/§11 tractable. Flagged as §15 Q8.

## 5. Current schema analysis

**Sufficient as-is for the recommended protocol (§14).** Specifically:

- `attempt_count` can serve three roles at once: retry counter, issuance size
  (`attempt_count` = tokens ever generated for the intent), and **fencing
  token** for outcome writes (a worker remembers the value it claimed with
  and conditions its write on it).
- `next_attempt_at` can serve as both the retry schedule and the **claim
  lease**: a claim pushes it to `now + lease`; a crashed worker's claim
  expires naturally when `now` passes it. The lifecycle CHECK
  (`PENDING ⇔ next_attempt_at IS NOT NULL`) already holds under this use.
- `intent_id` on tokens already gives I-ISS a durable key.
- `failure_class` already distinguishes `PERMANENT` from `RETRIES_EXHAUSTED`.

**What is not represented, and whether it matters:**

| Missing | Matters? |
|---|---|
| "In flight" vs "waiting for backoff" (both are `PENDING` with a future `next_attempt_at`) | Observability only. Logs can carry it. A `claimed_until`/`lease_expires_at` column would be allowed by D-52.6 ("scheduling information") if reviewers want it (§12 D2). |
| Durable "issuance materialised at" timestamp | Only matters for D-48 overlap with resend (§7.5). `MIN(token.created_at)` works until tokens are purged. Not a slice 2 need. |
| Provider message id | D-52.6 leaves it to implementation; logs suffice. Not needed for correctness. |
| Index for the worker's due-intent scan (`WHERE state='PENDING' ORDER BY next_attempt_at`) | Performance, not correctness. Likely a small migration in slice 2 (partial index on `next_attempt_at WHERE state='PENDING'`). Not decided here. |
| Per-attempt history | Not needed (D-52.6); every protocol step below works without it. |

**No schema change is proposed in this PR.**

## 6. Worker lifecycle

```text
loop:
  ids ← SELECT id, user_id FROM security_email_intent
        WHERE state='PENDING' AND next_attempt_at <= now
        ORDER BY next_attempt_at LIMIT n                       -- no lock; a hint only
  for each (intent_id, user_id):
    T1  "prepare attempt"  (short; identity-serialised)
    ──  provider submission  (no transaction, no lock)
    T2  "record outcome"   (short; conditional update)
```

**T1 — prepare attempt** (one transaction):

1. `lock_identity(user_id)` (`UserAccount … FOR UPDATE`, the D-36 anchor).
2. `SELECT intent … FOR UPDATE` with `populate_existing` (re-read **after**
   the identity lock, so it sees whatever a concurrent restart/verification
   committed).
3. If `state != 'PENDING'` or `next_attempt_at > now` → nothing to do
   (another worker has it, or it finished). Commit/rollback, next.
4. Validity (D-52.2): identity exists (else the row would already be gone by
   cascade), identity is `PENDING_VERIFICATION`, `now < send_deadline`, retry
   limit not reached. If invalid → write the terminal state here (§11) and
   commit. No token.
5. Otherwise: `attempt_count += 1`; `next_attempt_at = now + lease`; generate
   token in memory; insert `email_verification_token(intent_id, user_id,
   token_hash, created_at=now, expires_at=now+30min)`; read the recipient
   address from the locked identity into memory. **Commit.** (I-2 satisfied.)

**Provider submission:** build the message in memory; call the provider
with a timeout strictly shorter than the lease; classify the result (§10).
Plaintext and address are dropped from memory afterwards; nothing about
them is logged.

**T2 — record outcome** (one statement):

- Accepted → `UPDATE … SET state='SENT', finished_at=now, next_attempt_at=NULL
  WHERE id=:id AND state='PENDING'`. (Proposed: **not** fenced on
  `attempt_count` — acceptance is a fact, whichever attempt produced it.)
- Retryable / ambiguous → `UPDATE … SET next_attempt_at = :backoff
  WHERE id=:id AND state='PENDING' AND attempt_count=:claimed` (fenced), or
  `FAILED/RETRIES_EXHAUSTED` if the limit or deadline makes another attempt
  impossible.
- Permanent → `UPDATE … SET state='FAILED', failure_class='PERMANENT', …
  WHERE id=:id AND state='PENDING' AND attempt_count=:claimed` (fenced).
- 0 rows updated → someone else finished it (cancel, verify, delete, or a
  later attempt); log and move on. Never retry T2 into a terminal row.

T2 does not need the identity lock: it touches only the intent row, and
every competing writer (restart/verification cancel, another worker's T2) is
a conditional single-row update on the same row, serialised by its row lock
and re-evaluated by PostgreSQL under READ COMMITTED.

### 6.1 One intent across attempts (state traces requested in review)

Columns: `state`, `attempt_count` (ac), `next_attempt_at` (nat), tokens of
the intent. `L` = lease, `b(n)` = backoff after attempt n.

**Trace 1 — Unknown then Accepted (same issuance, two tokens)**

| Step | Writer | state | ac | nat | Tokens of intent X | Notes |
|---|---|---|---|---|---|---|
| 0 | registration commit | PENDING | 0 | t0 | — | budget consumed (D-52.5); issuance *decided* |
| 1 | T1 (worker W1) | PENDING | 1 | t1+L | A (exp t1+30m) | lease held by ac=1; issuance *materialised* |
| 2 | provider | | | | | **Unknown** (timeout after send) |
| 3 | T2 W1, fenced `ac=1` | PENDING | 1 | t1+b(1) | A | A kept: may be in a mailbox |
| 4 | T1 (W1 or W2) | PENDING | 2 | t2+L | A, B (exp t2+30m) | no budget; no supersession of A |
| 5 | provider | | | | | **Accepted** |
| 6 | T2, `state='PENDING'` | **SENT** | 2 | NULL | A, B | both valid until expiry / consumption |
| 7 | verification with A *or* B | SENT | 2 | NULL | consumed one, other deleted | `keep=record.id` deletes the sibling |

**Trace 2 — cancellation during an in-flight call (no resurrection)**

| Step | Writer | state | ac | nat | Tokens | Notes |
|---|---|---|---|---|---|---|
| 0 | registration commit | PENDING | 0 | t0 | — | |
| 1 | T1 (W1) | PENDING | 1 | t1+L | A | submission authorised here, once |
| 2 | provider call starts | | | | | no lock held |
| 3 | restart (or verification) under identity lock | **CANCELLED** | 1 | NULL | A deleted (restart: all unconsumed; verification: all but the consumed one) | restart also commits intent Y (new issuance) |
| 4 | provider | | | | | Accepted (email carries dead token A) |
| 5 | T2 `… WHERE state='PENDING'` | CANCELLED | 1 | NULL | — | **0 rows: no resurrection** |

**Trace 3 — worker crash after T1 (lease recovery)**

| Step | Writer | state | ac | nat | Tokens | Notes |
|---|---|---|---|---|---|---|
| 1 | T1 (W1) | PENDING | 1 | t1+L | A | |
| 2 | W1 dies | PENDING | 1 | t1+L | A | plaintext A gone |
| 3 | time passes `nat` | | | | | due again |
| 4 | T1 (W2) | PENDING | 2 | t3+L | A, B | same issuance; W1's fence (`ac=1`) is now stale |
| 5 | W1 zombie (if alive) T2 fenced `ac=1` | — | | | | 0 rows (failure/backoff); SENT would still apply (unfenced) |

**Transitions of a PENDING row** (all under the intent row lock; T1 also under the identity lock):

| Writer | Precondition | Effect |
|---|---|---|
| create | — | `(PENDING, ac=0, nat=created_at)` |
| T1 claim | `PENDING ∧ nat ≤ now ∧ valid` | `ac+1`, `nat=now+L`, one token inserted (same transaction) |
| T1 terminate | `PENDING ∧ nat ≤ now ∧ ¬valid` | `CANCELLED` or `FAILED` (§11 note B), `nat=NULL` |
| T2 accepted | `PENDING` | `SENT`, `nat=NULL` |
| T2 reschedule | `PENDING ∧ ac = mine` | `nat=now+b(ac)` |
| T2 fail | `PENDING ∧ ac = mine` | `FAILED`, `nat=NULL` |
| cancel (restart/verify) | `PENDING` | `CANCELLED`, `nat=NULL` (tokens deleted in the same transaction) |

Fencing argument: `ac` changes **only** in T1 claim, strictly increasing, and
T1 claim requires `nat ≤ now`. While a worker's lease is live (`nat > now`
and set by that worker), no claim can happen, so `ac = mine` holds. If `ac ≠
mine`, a later claim happened, which needed the lease to have expired; the
stale worker's fenced (scheduling/failure) writes are then no-ops. The only unfenced worker write
is `SENT`, which records a fact (some attempt of this issuance was accepted).
Only the current owner moves `nat` forward from a lease to a backoff, so a
backoff never shortens another worker's live lease.

## 7. Token issuance lifecycle

### 7.1 Within one intent

```text
intent I (PENDING, attempt_count=0)
  T1 → token A (I, created t0, expires t0+30m) → provider: ambiguous
  T2 → next_attempt_at = backoff
  T1 → token B (I, created t1, expires t1+30m) → provider: accepted
  T2 → SENT
```

Tokens A and B are both valid until their own expiry, consumption of either,
a restart, or verification (which deletes the other). Both are one issuance.
The user can verify with whichever email arrives. This is exactly the D-52.3
example.

### 7.2 Bound on the issuance

Tokens per issuance ≤ retry limit; each valid ≤ 30 min; no attempt starts
after `send_deadline`. So an issuance's tokens are all dead by
`send_deadline + 30 min` at the latest. Additional live hashes add no
meaningful guessing surface (256-bit secrets) and cannot activate anything
without the candidate credential (D-53).

### 7.3 Optional hygiene: deleting tokens that certainly never left

On a **definite** non-acceptance (permanent rejection, or a retryable error
the provider guarantees was not accepted, e.g. a 4xx/429 before acceptance),
T2 *could* delete that attempt's token row, since no one can hold it. On an
**ambiguous** outcome it must not be deleted. This is optional; the protocol
is correct without it. §15 Q7.

### 7.4 Where I-ISS can be broken by future code

The D-48 overlap rule ("newer token preferred; previous token valid ≤ 10
min") will be implemented with resend. If it is implemented as "when a token
is created, shorten every other unconsumed token of the identity to
`now + 10 min`", then **Token B shortens Token A of the same intent** — a
silent D-52.3 violation. The correct shape is keyed on intent:

```text
on materialising issuance J (first token of intent J):
  UPDATE email_verification_token
  SET expires_at = LEAST(expires_at, now + overlap)
  WHERE user_id = :u AND consumed_at IS NULL AND intent_id <> :J
```

Run under the identity lock. `LEAST` makes it idempotent across retries of J
(a later retry computes a later `now + overlap`, which never extends and
never further shortens). This is a sketch to illustrate I-ISS, **not** a
proposal to decide D-48's implementation here (§17).

### 7.5 What "issuance established" means

Three candidate instants:

| Candidate | Pros | Cons |
|---|---|---|
| (a) intent commit | Already durable; matches budget (D-52.5) | If the worker is backlogged, a resend's overlap clock for the *old* token starts before any new email exists — can trap the user D-48 is meant to protect |
| (b) first token-hash commit (first T1) | A new token genuinely exists; matches D-52.1 "token lifetime begins when generated for delivery"; known under the identity lock at that moment | Not stored as a column; derivable as `MIN(token.created_at)` only while tokens are not purged (or materialised by the §7.4 `UPDATE` at that moment, which needs no column) |
| (c) provider acceptance (`SENT`) | Closest to "new email is on its way" | Makes delivery outcome change token validity, which D-52.4 says delivery outcome must not do; also unknown after an ambiguous result |

**Resolved (§15 Q4): (b) is the materialisation boundary for future D-48
overlap; (a) is "issuance decided".** Deciding argument: a resend intent J
that never materialises (worker down, J deadline-cancelled with 0
attempts) must not shorten the user's existing token, because no new email
ever left. **Implementation is deferred to the resend task. Slice 2 must not
implement D-48 opportunistically.**

## 8. Crash matrix

All rows assume the recommended protocol (§6, §14).

| # | Crash point | Durable state after crash | Recovery | Same issuance? | Duplicate email possible? |
|---|---|---|---|---|---|
| 3/5 | During T1, before commit (incl. token generated in memory) | Unchanged: T1 rolled back by PostgreSQL when the connection dies; locks released | Intent still due; next poll retries | Yes (nothing happened) | No |
| 6 | After T1 commit, before provider call | `attempt_count+1`, `next_attempt_at = now+lease`, token A hash stored; plaintext lost | Lease expires → intent due again → T1 generates token B | **Yes** (same `intent_id`) | No (A never left) |
| 7 | During provider call / before response | As in 6; provider may or may not have accepted | Same as 6 | Yes | **Yes** — at-least-once (D-51) |
| 8 | Provider accepted, worker dies before T2 | As in 6; provider accepted A | Same as 6; B is sent too unless the provider's idempotency key dedupes it (§10.3) | Yes; A and B both valid | Yes, unless deduped |
| 4 | Worker restarts with stale claims | Leases in `next_attempt_at` | Nothing special: stale claims expire; restart is stateless | Yes | As above |
| — | Crash after T2 | Terminal or rescheduled | Nothing to do | — | No |

Why `attempt_count` is incremented **at claim (T1)** rather than on failure:
an intent that crashes the worker deterministically (poison message) still
reaches the retry limit and terminates, instead of looping forever.
Consequence: a crash "costs" one attempt. Operationally acceptable;
§15 Q9 if reviewers disagree.

Why the brief's case 6 is not a problem (restating §0): retrying the same
intent with a fresh token is the *defined* behaviour of D-52.3, not a
workaround.

## 9. Concurrency matrix

| # | Scenario | Resolution under §6 | Notes |
|---|---|---|---|
| 1 | Two workers select the same due intent | Both reach T1 step 1; `lock_identity` serialises them. The second re-reads the intent after the first commits and sees `next_attempt_at > now` → skips. | Correct without `SKIP LOCKED`. The scan is a hint, not a claim. |
| 2 | A claimed it (T1 committed, in provider call); B looks at it | B's scan does not return it (`next_attempt_at` in the future) | — |
| 2′ | A is slower than its lease (provider hung past timeout+margin) | B re-claims, `attempt_count` = A's+1, token B. Both may submit (at-least-once). A's fenced failure write is a no-op; A's SENT write is accepted (unfenced) if B has not finished. | Prevented in practice by `provider timeout << lease`. Not a D-52.3 problem: same intent. |
| 3 | Worker crashes holding a lock | Locks exist only inside T1 (and the one-statement T2); a dead connection aborts the transaction and releases them. A *hung* (not dead) connection is bounded by `idle_in_transaction_session_timeout` / `lock_timeout` | No lock is ever held across network I/O (I-8) |
| — | Worker vs restart/verification on the same identity | All take the identity lock first, then the intent row (I-8) → no deadlock cycle; they serialise | Restart/verification may wait for one short T1 (no I/O inside) |
| — | Worker T2 vs restart's `cancel_unsent_intents` on the intent row | Both are conditional on `state='PENDING'`; PostgreSQL re-evaluates the second after the first commits; first terminal write wins (I-5) | See §11 for what the final state *means* |

**Claim approaches considered (brief item 27):**

| Approach | Verdict |
|---|---|
| Hold `SELECT … FOR UPDATE [SKIP LOCKED]` for the whole attempt, including the provider call | **Rejected.** I-2 requires committing the token hash *before* the call, which releases the lock (or needs a second connection). Holding the intent lock across I/O would also block restart/verification's `cancel_unsent_intents` behind a network call, and taking the identity lock after the intent lock inverts I-8 → deadlock risk with restart. |
| `FOR UPDATE SKIP LOCKED` in a short batch-claim transaction (`UPDATE … WHERE id IN (SELECT … SKIP LOCKED LIMIT n) RETURNING`) | Viable as a throughput optimisation; does not by itself handle validity (it does not hold the identity lock) and still needs a lease for crash recovery. |
| Atomic state transition to an `IN_PROGRESS` state | **Excluded by locked text**: D-52.4 says retry is in-progress, not a state, and the state CHECK has four values. A lease achieves the same without a new state. |
| Lease in `next_attempt_at` + `attempt_count` fencing, inside the identity-serialised T1 | **Recommended** (§14). No new column, no new state, recovery is automatic. |
| Lease in a dedicated `claimed_until` (+ optional `claimed_by`) column | Viable alternative (§12 D2): clearer observability; needs a migration; allowed by D-52.6. |
| Advisory locks | Session-scoped advisory locks die with the connection (good) but are invisible to normal queries and to the identity anchor; no advantage over the above. |

## 10. Provider result matrix

### 10.1 Minimum abstraction (brief item 24)

```text
send(recipient: str, message: rendered in memory, idempotency_key: str)
  → Accepted(provider_message_id: optional, log-only)
  | Retryable(reason_code)          -- definitely not accepted, may succeed later
  | Permanent(reason_code)          -- definitely not accepted, will not succeed
  | Unknown(reason_code)            -- may or may not have been accepted
```

Contract: never raises for provider conditions (only programming errors);
never logs or returns the message body, token or URL; reason codes are
coarse, provider-agnostic enums for logs; has its own request timeout
(< lease). A local "console/file" fake is needed for development and tests
— it must not write tokens anywhere persistent (open question for dev
ergonomics, §15 Q12).

### 10.2 Classification (brief item 25)

| Result | Meaning | Examples (D-51) | Intent handling | Token handling |
|---|---|---|---|---|
| **Accepted** | Provider acknowledged the submission (D-52.4 "sent") | 2xx with message id | `SENT` | keep |
| **Retryable** | Not accepted; transient | 429, 5xx *with* a "not processed" guarantee, connection refused before request sent | backoff, or `FAILED/RETRIES_EXHAUSTED` at limit/deadline | keep, or delete (§7.3) |
| **Permanent** | Not accepted; will not be | invalid recipient, invalid provider configuration (D-51), policy rejection | `FAILED/PERMANENT` | keep, or delete (§7.3) |
| **Unknown** | Request may have reached the provider | timeout after send, connection reset mid-response, 5xx without guarantee | treat as Retryable for scheduling | **keep** (may be in a mailbox) |

Note: D-51 lists "provider 5xx" and "timeout" as *transient*. Under this
table some of those are *Unknown*. That is a refinement of the handling, not
of the class: both are retried; Unknown only additionally forbids deleting
the token. §15 Q7.

**Configuration faults (resolved, §15 Q10).** D-51 places invalid provider
configuration in the Permanent class, so the delivery outcome is
`FAILED/PERMANENT`. There is no fifth delivery outcome. Delivery
classification is kept separate from the worker's *operational response*.
A worker may additionally alert and trip an optional circuit breaker. While
the breaker is open the worker **claims nothing** (runs no T1), so queued
intents keep their `PENDING` state, attempt count and deadlines, and
durable intent semantics are unchanged. The breaker only limits how many
intents reach the Permanent outcome during a misconfiguration; it never
reclassifies them. Residual cost, accepted: the intents attempted before the
breaker trips end `FAILED/PERMANENT`, with no budget refund (D-52.5). Mapping
a vendor error to "configuration fault" must be specific enough that a
provider-side *temporary* authentication outage is classified Retryable,
not Permanent (vendor mapping, implementation detail).

### 10.3 Ambiguous outcome without a second issuance (brief item 26)

By I-ISS, an ambiguous attempt followed by a retry is **never** a second
issuance: the retry's token carries the same `intent_id`. The only cost is a
possible duplicate email, which D-51 accepts (at-least-once).

Optional mitigation (D-51 permits it): use **`intent_id` as the provider
idempotency key** for every attempt of the intent. If attempt 1 was
accepted, attempt 2 is deduplicated by the provider and the user receives
only token A's email — which is still valid, because B never supersedes A.
Caveats, provider-dependent: idempotency windows are finite; some providers
reject a reused key with a *different* payload (B's token differs) with a
distinct error that must be classified as "Accepted-earlier", not Permanent.
Using `(intent_id, attempt_count)` instead gives no dedup at all. **Not
decided** — depends on vendor (D-22 leaves the vendor open). §15 Q11.

## 11. Cancellation and deadline races

### 11.1 Re-checks immediately before submission (brief item 33)

All in T1, under the identity lock, after re-reading the intent:

1. intent `state = 'PENDING'` (not cancelled/finished);
2. intent due: `next_attempt_at <= now` (not claimed by another worker);
3. identity exists (implied: the row cascade-deletes);
4. identity `status = PENDING_VERIFICATION` and `email_verified_at IS NULL`
   (purpose `EMAIL_VERIFICATION`);
5. `now < send_deadline` (or the stricter `now + lease <= send_deadline`,
   §15 Q5);
6. `attempt_count < retry_limit`.

7. the identity has recorded D-20 consent (`_has_registration_consent`).
   This can't fail today, because every intent-creating path records consent
   in the same transaction, but it is kept as cheap defence in depth: one
   indexed query under the identity lock T1 already holds. If it fails, the
   intent is invalid and ends `CANCELLED` (§15 Q13).

Nothing is re-checked *after* T1 commits. The provider call happens after
the locks are released, by necessity (I-2). That window is the subject of
§11.2.

### 11.2 Lifecycle races (brief items 12–16, 34, 35)

| # | Event, while the intent is queued or in flight | Before T1 | Between T1 commit and T2 |
|---|---|---|---|
| 12 | **Identity verified** (with a token from this or an earlier attempt) | Verification cancels the intent → T1 sees `CANCELLED`, sends nothing | Verification consumes one token, deletes the others (incl. this attempt's), cancels the intent. The email still goes out with a now-deleted token: dead link, no security effect. T2 no-ops. **Final state `CANCELLED` although an email was accepted** — see note A. |
| 13 | **Registration restart** | Restart cancels the intent and creates a new one → T1 of the old one sees `CANCELLED` | Restart deletes the token and cancels the intent. The email goes out with a dead token for the *old* candidate credential. Even if the row survived, D-53 makes it useless (credential changed). T2 no-ops. Same note A. |
| 14 | **Identity deleted** | Cascade removes intent and tokens; T1's re-read finds nothing | Same; T2 updates 0 rows. Recipient address existed only in worker memory for that attempt (D-52.6). |
| 15 | **`send_deadline` passes** | T1 terminates the intent (note B) | A submission already decided in T1 completes; its outcome is recorded truthfully (`SENT` if accepted). No new attempt starts. |
| 16 | **Intent cancelled while a worker is processing it** | = 12/13 | = 12/13. Cancellation never waits for the provider (it needs only the intent row lock, which the worker does not hold during I/O). |

**Resolution rule (proposed):** *the decision to submit is made once, in T1,
under the identity lock; terminal writes are conditional on `PENDING`; the
first terminal write wins and is never overwritten.* This is consistent with
D-52.2's statement that the send-time check is hygiene and the security
boundary is consumption: every race above ends with either no token or a
token that cannot be consumed.

**Note A — does `CANCELLED` stay truthful?** D-52.4 defines `CANCELLED` as
"the intent became invalid **before sending**". In rows 12/13 (right column)
the provider may have accepted the email, but the intent ends `CANCELLED`.
Options: (i) read D-52.4's "before sending" as "before `SENT` was recorded"
— a documentation clarification; (ii) let T2 overwrite `CANCELLED → SENT` —
violates I-5 and races with restart semantics; (iii) make cancellation skip
in-flight intents — breaks D-52.2's "cancels the corresponding unsent
intents in the same transaction". **Resolved (§15 Q6): no resurrection,
option (i) in substance.** The wording of D-52.4 is left untouched here; a
clarification note is a documented follow-up (§16 F-1).

**Note B — deadline terminal state.** If the deadline passes with
`attempt_count = 0` (worker backlog / outage), D-52.2 lists deadline expiry
as an *invalidity*, and D-52.4 maps invalidity to `CANCELLED`. If it passes
after ≥1 transient/unknown attempt, the enum comment on
`RETRIES_EXHAUSTED` ("until the retry limit **or deadline**") points to
`FAILED`. **Resolved (§15 Q5): `attempt_count = 0 → CANCELLED`; `≥ 1 →
FAILED / RETRIES_EXHAUSTED`.** Deadline cancellations stay distinguishable
from restart/verification cancellations without a new column
(`finished_at ≥ send_deadline`).

Clock note: `next_attempt_at`, `send_deadline` and token expiry are compared
with application time (`utc_now_naive`), and the lease makes workers compare
each other's timestamps. Clock skew between worker hosts shortens or
lengthens leases. Using database time (`now()`) for the lease comparison, or
a lease margin well above expected skew, is an implementation choice;
§15 Q14.

## 12. Candidate designs

| | Design | Summary |
|---|---|---|
| **D1** | Lease in `next_attempt_at`, fence on `attempt_count`, identity-serialised T1, fresh token per attempt | **Agreed** for slice 2 (§14) |
| **D2** | D1 with a dedicated `claimed_until` column (± `claimed_by`) | Same protocol, explicit lease |
| **D3** | Row lock (`FOR UPDATE SKIP LOCKED`) held across the provider call | Classic "lock the job while working" |
| **D4** | One token per intent, **derived** as `HMAC(server_key, intent_id)` so it can be recomputed after a crash | Makes the brief's "one token" model crash-safe without storing it |
| **D5** | One token per intent, **encrypted** plaintext stored at rest | Same goal, by storage |
| **D6** | One token per intent; on a crash after hash commit, abandon the intent and create a new one | Same goal, by abandonment |
| **D7** | Separate `verification_issuance` table between intent and token | Make "issuance" a first-class row |

## 13. Advantages / disadvantages

| | For | Against | Fit with locked text |
|---|---|---|---|
| D1 | No schema change; automatic crash recovery; matches D-52.3 literally; no new infrastructure | `PENDING` conflates in-flight and backoff (observability); lease tuning vs provider timeout; overloads two columns | Fits D-51, D-52.1–.6 |
| D2 | Clearer ops view; lease separate from schedule | Migration; one more column to keep consistent with the lifecycle CHECK | Fits (D-52.6 allows scheduling info) |
| D3 | Simple mental model | Incompatible with I-2 on one connection; I/O under lock; blocks restart/verification behind provider calls; lock-order inversion with the identity anchor | Conflicts with I-2 and I-8 |
| D4 | One token per intent survives crashes; nothing token-like stored | Introduces a long-lived signing key: key management, rotation, and a single key that can mint every past/future token — the "token encryption or key-management architecture" D-52 explicitly excludes; random-secret + digest model of §6.2 changes | **Excluded** by "Not part of D-52" |
| D5 | Same as D4 | Stores recoverable token material: contradicts "plaintext token material is never persisted" in spirit, and is explicitly excluded key-management architecture | **Excluded** (D-52.6, "Not part of D-52") |
| D6 | No key, no storage | A crash creates a new issuance: consumes budget (contradicts D-52.5 "worker retries do not consume budget"), starts D-48 supersession of the user's possibly-delivered token, and a worker cannot create intents without the abuse checks | **Violates** D-52.3/D-52.5 |
| D7 | Explicit concept | Issuance is 1:1 with intent (merge into an unsent intent keeps it 1:1), so the table duplicates the intent row | Unnecessary |

**Brief item 20 (encrypted token at rest):** not necessary (D-52.3 already
allows a fresh token per attempt), arguably not permissible (D-52.6 and
"Not part of D-52"), and a real complication (keys, rotation, a decryptable
store of live credentials). Recommend: no.

**Brief item 21 (in-memory only, still D-52.3 under crash):** yes — *because*
D-52.3 defines the issuance as the intent's token set. In-memory-only
plaintext plus committed digest plus "retry generates a fresh token for the
same intent" satisfies D-52.1, D-52.3 and D-52.6 together. It would *not*
satisfy a "one token per issuance" rule; that rule does not exist in the
locked text.

**Brief item 22 (abandon/reconcile an incomplete issuance):** an intent whose
latest token's plaintext was lost is not abandoned; the next attempt simply
continues the same issuance. The orphaned token is not reconciled; it expires
or is deleted by restart/verification. An issuance ends only when its intent
reaches a terminal state. No "reconciliation" step is needed.

## 14. Agreed protocol baseline (D1)

Agreed in the council convergence pass on PR #85; P-6a confirmed as
Option 1 in the closing pass. The discussion is closed. This is the input to the slice 2
implementation task. It is a protocol within D-51/D-52/D-53, not a new
decision.

**Concepts**

- **P-1 Intent, issuance, token.** An intent is the durable obligation to
  send one security email. An issuance is the token material generated
  while processing that intent, and is **identified by
  `SecurityEmailIntent.id`**. All tokens generated across attempts of the
  same intent are one issuance. A resend (new intent) and a registration
  restart (new intent) are new issuances. Fresh token per provider attempt;
  no token encryption, no derivation, no issuance table.

**Attempt preparation (T1)**

- **P-2 One transaction, identity-serialised.** Lock order is identity →
  intent → token. Re-read the intent after the identity lock. Then
  re-check §11.1 items 1–7, consent included. Then either terminate the
  intent (§11, note B) or prepare one attempt.
- **P-3 Attempt invariant.** *Every committed provider attempt increments
  `attempt_count` exactly once and commits exactly one token hash in the
  same T1 transaction. No token row may be created outside this
  attempt-preparation path.* Hence `attempt_count` = tokens ever committed
  for the intent, and `COUNT(surviving token rows of the intent) ≤
  attempt_count`, because rows are later deleted by verification, restart,
  cascade or hygiene. Crashes after T1 count as attempts.
- **P-4 Plaintext boundary.** *The worker never constructs, sends or
  persists an email containing a token unless that token's hash has
  **confirmably** committed in T1.* The sequence is generate → hash →
  insert hash → COMMIT (acknowledged) → only then build and submit the
  message. If the commit outcome is unknown to the worker (error or lost
  acknowledgement), the plaintext is discarded and the durable intent
  recovers through a later attempt after the lease. The plaintext and the
  recipient address exist only in memory, between the confirmed T1 commit
  and the provider submission.

**Lease and fence**

- **P-5 `next_attempt_at`.** Defined only while `PENDING`: *the earliest
  time the intent may be claimed; while a claimed attempt is active, it is
  also that attempt's lease deadline.* Its values are `created_at`
  initially, `now + lease` at claim, and `now + backoff` after a Retryable
  or Unknown result. It is NULL when terminal (already enforced by
  `ck_security_email_intent_lifecycle`). There is no `IN_PROGRESS` state,
  no lease column and no long-held lock. `SKIP LOCKED` is not needed for
  correctness but is allowed for throughput.
- **P-6 Fence.** *`attempt_count` is the fencing value captured by the
  worker at claim. The attempt fence owns mutable scheduling and failure
  state; it does not own the historical fact that the issuance was
  accepted by the provider.* Only the worker whose captured value equals
  the current `attempt_count` may write retry/backoff scheduling
  (`next_attempt_at`) or a `FAILED` outcome. **A stale worker (one whose
  lease expired and was re-claimed) may not mutate retry, scheduling or
  failure state.** Those fenced updates are no-ops for it, and this must be
  covered by tests (slow-provider and crash-takeover cases, §6.1 Trace 3).
- **P-6a `SENT` is not fenced (confirmed, Option 1).** *A stale worker may
  record `SENT` only if the intent is still `PENDING`. This records
  provider acceptance for the issuance and is not a lease-owned state
  transition.* `SENT` answers "was this issuance accepted by the
  provider?", not "did the current lease holder achieve acceptance?".
  Consequences:
  - Once the intent is no longer `PENDING`, no worker, stale or current,
    can overwrite `SENT`, `FAILED`, `CANCELLED` or scheduling state.
  - Once `SENT` is committed, every later T2 from any attempt is a no-op.
  - `CANCELLED` never becomes `SENT`, even if an already-started call
    later reports acceptance (P-10).
  - Precision: first terminal write still wins (P-9). If attempt A was
    accepted but the current owner B commits `FAILED` *before* A's late
    `SENT` arrives, `FAILED` stands. Option 1 records acceptance whenever
    it is observed while the intent is still `PENDING`, but it is not a
    guarantee that every accepted issuance ends `SENT`. This is acceptable:
    token validity never depends on intent state (P-13).

**Provider and outcome (T2)**

- **P-7 Provider call** happens outside any transaction or lock. Its
  timeout is below the lease. It returns one of Accepted / Retryable /
  Permanent / Unknown (§10). Invalid provider configuration is Permanent
  (D-51). Alerting and an optional breaker are operational behaviour and
  are not a delivery outcome (§10.2).
- **P-8 Provider idempotency** is an optimisation inside the provider
  abstraction, never a correctness dependency. An idempotency conflict or
  ambiguous response must never be classified Permanent.
- **P-9 T2 and terminal states.** All T2 writes are conditional on
  `state='PENDING'`. The first terminal write wins and is never
  overwritten. There is no `CANCELLED → SENT` transition.
- **P-10 Cancellation in flight (no resurrection).** Once T1 commits and
  authorises a submission, a concurrent cancellation (restart or
  verification) may invalidate the intent and delete the token before the
  provider accepts. The already-started call may still complete, but its
  result never resurrects the intent.

**Retry and deadline**

- **P-11 Retry.** Bounded exponential backoff with jitter. If the next
  attempt would fall at or after `send_deadline`, or the retry limit is
  reached, go straight to `FAILED/RETRIES_EXHAUSTED` instead of scheduling
  an attempt that can never legally run.
- **P-12 Deadline terminal state.** If the deadline is reached with
  `attempt_count = 0`, the intent ends `CANCELLED`. With `attempt_count ≥
  1`, it ends `FAILED/RETRIES_EXHAUSTED`. An attempt may start only if
  `now < send_deadline` at T1. An attempt started before the deadline
  completes, and its outcome is recorded truthfully.

**Validity and scope**

- **P-13 Token validity is independent of intent state.** Verification
  never consults the intent (as on `dev`). A token from an attempt whose
  intent later ended `FAILED` (for example after an Unknown result) stays
  usable under the normal conditions: unconsumed, unexpired, current
  candidate credential.
- **P-14 Lock and I/O guidance.** Identity → intent → token; no provider or
  network I/O while holding any of these locks.
- **P-15 Out of slice 2:** D-48 overlap (boundary agreed in §7.5,
  implementation deferred to resend), the resend endpoint and pending
  cleanup. *(Slice 3 implements the overlap and the resend endpoint;
  pending cleanup remains out.)*

**Locked architecture vs operational policy (brief item 32):**

| Locked (by D-51/D-52/D-53, as read here) | Operational / implementation |
|---|---|
| Asynchronous, at-least-once, PostgreSQL outbox | Poll interval, batch size, number of workers |
| Validity re-check under the identity anchor before send | Lease length, provider timeout |
| Hash committed before plaintext leaves | Backoff base/cap/jitter |
| Retries of an intent are one issuance; no budget | Retry limit (none exists in config yet) |
| Transient retried with *bounded* backoff; permanent not retried indefinitely; invalid provider configuration is Permanent | Error-to-class mapping per vendor; alerting; optional circuit breaker (claims nothing while open) |
| Terminal states SENT/FAILED/CANCELLED; retry is not a state | Whether to delete definitely-unsent tokens |
| No per-attempt table; no recipient/body/token persisted | Idempotency-key use (vendor-dependent) |
| Send deadline bounded at intent creation | Deadline length (3600 s default today) |

## 15. Resolution of the review questions

Council: initial pass, then convergence pass (Roshan, PR #85, 2026-10-07).

| # | Question | Resolution | Where |
|---|---|---|---|
| Q1 | Issuance semantics | **ACCEPTED.** An issuance is identified by its intent; several tokens may belong to one issuance. The brief's "one token per intent" model was the wrong abstraction | §0, §3, P-1 |
| Q2 | Is an attempt a claim? | **ACCEPTED.** `attempt_count` = tokens ever committed; surviving rows `≤` it; crashes count; plaintext discarded if the T1 commit outcome is unknown | P-3, P-4 |
| Q3 | Lease representation | **ACCEPTED: D1** (lease in `next_attempt_at`, fence on `attempt_count`). A lease column is not needed without an operator retry-now/drain action. **P-6a confirmed as Option 1:** `SENT` is unfenced but conditional on `PENDING`; the fence owns scheduling and failure state only. Fully fencing T2 was rejected because it could record `FAILED` for an issuance whose email was accepted, and it adds a retry and a duplicate email when the current owner gets Unknown | §6.1, P-5, P-6, P-6a |
| Q4 | "Issuance established" for D-48 | **ACCEPTED:** first token-hash commit materialises the issuance; intent commit decides it. **Implementation deferred** to resend; not in slice 2 | §7.5, P-15 |
| Q5 | Deadline terminal state | **ACCEPTED:** 0 attempts → `CANCELLED`; ≥ 1 → `FAILED/RETRIES_EXHAUSTED`; fail immediately when the next retry cannot run before the deadline | §11 note B, P-11, P-12 |
| Q6 | Cancellation during flight | **ACCEPTED: no resurrection**; no `CANCELLED → SENT`. D-52.4 wording follow-up recorded, not changed here | §6.1 Trace 2, P-9, P-10, §16 F-1 |
| Q7 | Delete tokens of definitely-unsent attempts | **ACCEPTED as optional hygiene**, not correctness; never for Unknown | §7.3 |
| Q8 | Lock order / no I/O under lock | **ACCEPTED** as engineering guidance | P-14 |
| Q9 | Duplicate email after Unknown | **ACCEPTED** for v1 (D-51 at-least-once) | §10.3 |
| Q10 | Configuration errors | **REWORKED.** Invalid provider configuration is `FAILED/PERMANENT` per locked D-51; no `SystemFault` delivery outcome. Alerting and an optional breaker are operational only; while open the breaker claims nothing, so durable semantics are unchanged | §10.2, P-7 |
| Q11 | Provider idempotency key | **ACCEPTED** as an optimisation behind the abstraction, never a correctness dependency; conflicts and ambiguous responses never Permanent | §10.3, P-8 |
| Q12 | Dev/test provider | **ACCEPTED** as implementation and test hygiene: no live token material persisted or logged | §10.1 |
| Q13 | Consent re-check in T1 | **ACCEPTED** as defence in depth | §11.1 item 7 |
| Q14 | DB time vs app time for leases | **Implementation detail** for slice 2 (DB time preferred where practical) | §11 clock note |
| Q15 | Pre-D-53 pending identities | **ACCEPTED:** the worker does not care; restart/resend recover them | §2 |

## 16. Follow-ups outside this PR

- **F-1 D-52.4 wording clarification (council).** "`CANCELLED` — the intent
  became invalid before sending" should be clarified to distinguish the
  durable authorisation and cancellation boundary (T1 / the cancelling
  transaction) from the provider-acceptance race the system cannot control
  (§11 note A, P-10). This would be a "(Clarified by …)" note on locked
  text, made by the council. It is **not** a new decision and is not made
  in this PR.
- **F-2 Slice 2 implementation task.** Worker, provider abstraction and
  fake, and send-time token path per §14. Expected small schema work: a
  partial index for the due-intent scan, and a token-lifetime setting for
  the D-49 30-minute value. Scoped separately.
- **F-3 Resend task.** D-48 overlap at materialisation, keyed on
  `intent_id` (§7.4, §7.5); merge into an existing unsent intent (D-52.2);
  must not reuse `_invalidate_verification_proofs`. *(Done in slice 3: the
  cap runs only in the T1 that commits an intent's first token; an unsent
  intent is eligible for a merge unless T1 would finish it under P-12.)*

## 17. Explicitly NOT decided here

- Any implementation, code, schema or migration (including the worker
  index and any `claimed_until` column).
- The email vendor, its idempotency semantics, templates, link format and
  sender configuration (D-22).
- Numeric settings: lease, timeout, backoff, retry limit, deadline,
  token lifetime config key.
- The D-48 overlap implementation and the resend endpoint (including merge
  into an existing unsent intent).
- Pending-identity cleanup (D-17) and consent-row handling.
- Password-reset intents (D-10), beyond not precluding them.
- Provider callbacks, bounces, complaints, suppression (D-52.7, deferred).
- Any new decision (no D-54). Q1, Q5 and Q6 were resolved as readings
  of the locked text. The only change to locked wording identified is the
  D-52.4 clarification (§16 F-1), which is a council matter outside this
  PR.
