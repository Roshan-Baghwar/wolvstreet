# Identity → Product Participant Boundary

Technical note for Phase 2 Task 03. Product intent lives in
[WOLVSTREET_Product_Architecture_v2.md](WOLVSTREET_Product_Architecture_v2.md);
identity itself is described in
[identity-and-authentication.md](identity-and-authentication.md).

> **Clean-slate amendment (Phase 2, Task 09).** The **rule** below (identity ≠
> product participation; each product domain owns its participant record keyed
> by `user_id`; no `ProductMembership`) remains in force. The **`Student`
> mechanism** this note describes is legacy and is **settled for complete
> retirement** ([WOLVSTREET_PreProduction_Clean_Slate_Decisions.md](WOLVSTREET_PreProduction_Clean_Slate_Decisions.md) D4).
> That covers `student.user_id`, the backfill, `academy_participants`, and
> `reconcile_student_identities`. WOLVSTREET is pre-production, so `Student` is
> not a historical anchor, its rows need no preservation, and no v2 participant
> links to it. The sections "Why `Student` is not deleted or renamed yet" and
> "Future direction" are superseded as amended below. The rest of this note
> describes the current code until the clean-slate implementation removes it.

## Rule

```text
UserAccount = canonical WOLVSTREET identity     (who is this person, how do they sign in)
Student     = legacy/current Academy-domain participant record
Product participation ≠ identity
Product membership is owned by the corresponding product domain
```

An identity never implies participation in any product, and a product
participant record never grants a role. Each product domain owns its own
participant record and its own link to the identity:

```text
UserAccount
   ├── Academy participant   student.user_id            (this task, legacy record)
   ├── Lab member            future Lab-owned record    (not built)
   ├── Floor participant     future Floor-owned record  (not built)
   └── Mind relationship     future Mind-owned record   (not built)
```

There is deliberately **no generic `ProductMembership` table**. Academy, Lab,
Floor and Mind have different lifecycles, eligibility, billing and consent
rules; a shared table would either be too thin to be useful or would couple
their rules. The convention a new domain follows is: its participant table
carries a `user_id → useraccount.id` foreign key (unique if the domain allows
one participant record per person), and its service resolves the identity. The
identity layer (`app/models/identity.py`, `app/services/identity.py`,
`app/core/deps.py`, auth routes) must not import or query product records; a
test (`test_identity_layer_does_not_reference_product_participation`) guards
this.

## Schema (migration `b8d3e6f1a2c5`, from `a3f1c9e7b2d4`)

| Object | Definition |
|---|---|
| `student.user_id` | `UUID NULL` |
| `fk_student_user_id_useraccount` | `FOREIGN KEY (user_id) REFERENCES useraccount(id)` (no cascade; identities are disabled, not deleted) |
| `uq_student_user_id` | unique index on `user_id` — at most one Academy participant record per identity; any number of `NULL`s |

Nothing else changes: `student.id` values, `student.email` (still unique, not
re-cased), `enrollment.student_id → student.id` and every table hanging off
`enrollment` (consent, payments, billing orders, membership periods, terms,
attendance, evaluation history) are untouched.

`NULL` means **unresolved**: the legacy record has not been tied to an
identity. That is a valid, expected state — most historical students have no
login — and nothing in the application requires a link today.

## Backfill and reconciliation policy

The migration links a student to an identity only when all of these hold:

1. `lower(trim(student.email))` equals a `useraccount.email` (identity emails
   are unique and stored lower-case, so there is at most one candidate);
2. no other student has the same normalised email;
3. that identity is not already linked to another student.

Otherwise the row stays `NULL`. Account status and roles are ignored: a
DISABLED identity is still the same person, and linking grants nothing.

| Case | Result |
|---|---|
| Student + matching identity (email equal ignoring case/whitespace) | linked |
| Student without matching identity | unresolved (`no_matching_identity`) |
| Identity without Student | nothing to do; the identity simply has no Academy record |
| Two students whose emails differ only by case, one identity | both unresolved (`ambiguous_student_email`) — never guessed |
| Identity already linked to a different student | unresolved (`identity_already_linked`) |

The same rule is implemented in `app/services/academy_participants.py`
(`plan_student_identity_reconciliation`, `reconcile_student_identities`) so it
can be re-run after identities are provisioned later. Tests assert the service
and the migration SQL produce identical links on PostgreSQL.

```powershell
python -m app.scripts.reconcile_student_identities            # dry run: report links and unresolved reasons
python -m app.scripts.reconcile_student_identities --apply    # persist unambiguous links only
python -m app.scripts.reconcile_student_identities --link-student <student_id> --to-user <user_id>
```

`--link-student/--to-user` is the explicit, operator-confirmed resolution for
unresolved rows (e.g. a person who used a different email for Academy). It
refuses when either record is missing, the student is linked to someone else,
or the identity already has an Academy record. Unlinking is not provided; do
it in a reviewed database change if ever needed.

Student creation and lead conversion do **not** link automatically; run the
reconciliation after provisioning identities.

## Downgrade

Downgrading drops `student.user_id` only when every existing link is one the
backfill rule would re-derive, so re-upgrading restores exactly the same
links. If any link was made explicitly (or otherwise differs from the rule)
the downgrade refuses with `Refusing downgrade: … reconciled explicitly`
rather than silently losing it — the same guard style as migration
`a3f1c9e7b2d4`.

## Service / API surface

- `academy_participant_for_user(session, user_id)` — the Academy participant
  record for an identity, or `None` (which says nothing about other products).
- `link_student_identity(session, student_id, user_id)` — explicit link; caller
  commits.
- `StudentResponse` (`POST/GET /students`, `GET /students/{id}`, lead
  conversion) gains a nullable `user_id`. No other API changed; no endpoint
  was added. `/auth/me` still returns identity data only.

### `student_id` is a legacy identifier

`student_id` in existing Academy, enrollment, consent, finance, evaluation and
Lab-eligibility APIs is a **legacy Academy-domain identifier**, not the
canonical WOLVSTREET identity identifier (`UserAccount.id`). Those APIs keep
using it during the transition.

## Why `Student` was not deleted in Task 03 (superseded)

> Superseded by the Clean-Slate Decisions (Task 09). These were Task 03's
> reasons for keeping `Student` at the time. Because WOLVSTREET is pre-production
> and its rows are test data, they no longer apply. `Student` and every table
> keyed through it are retired together in the clean-slate implementation.

- Every enrollment and, through it, consent, payment, billing, membership
  period, term, attendance and archived evaluation row references
  `student.id`. Re-keying those to `user_id` in one migration would rewrite
  financial and legal history and would force identity resolution for rows
  that have no trustworthy match.
- Most historical students have no identity; the schema must keep them.
- Legacy `Student` also anchors current Lab enrollments. Linking a student to
  an identity is **not** Lab membership, and the existing "Lab requires an
  active Academy enrollment or graduation" rule
  ([wolvs-lab-foundation.md](wolvs-lab-foundation.md)) is legacy behaviour
  that this boundary does not encode or extend; a test asserts linking does
  not change Lab eligibility.

## Future direction (amended in Task 09)

1. The legacy `Student` mechanism (`student.user_id`, backfill, reconciliation
   service and CLI) retires completely in the clean-slate implementation. It is
   not reconciled, migrated, or kept as history.
2. Academy v2 introduces its own participant/registration records keyed by
   `user_id` on the fresh V2 migration baseline, with no link to `Student`.
3. Lab V1 introduces a Lab-owned member record keyed by `user_id`, with its own
   admission policy and no Academy input.
4. Floor and Mind follow the same pattern when built.
5. Identities are provisioned through the identity domain
   (`create_user(..., roles=[MEMBER])` today; public signup is an open decision,
   Academy OQ-1).
