# Identity → Product Participant Boundary

Technical note, established in Phase 2 Task 03, rewritten in Phase 2 Task 10
and reconciled with the Layer 1 architecture (D-01 to D-53) on 2026-10-06.
Product intent lives in
[WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md](WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md);
the identity architecture in
[WOLVSTREET_Layer1_Authentication_Identity_Architecture.md](WOLVSTREET_Layer1_Authentication_Identity_Architecture.md)
(D-01, D-12, D-19); the identity implementation in
[identity-and-authentication.md](identity-and-authentication.md).

## Rule

```text
UserAccount identity  ≠  product participation  ≠  authorization
(who is this person,     (owned by each product      (global operator roles
 can they sign in)        domain: Academy, Lab, …)    STAFF, MENTOR, ADMIN)
```

These are independent dimensions (Layer 1 D-12, D-19):

- An identity never implies participation in any product, and a product
  participant record never grants a role.
- An identity's lifecycle state (`PENDING_VERIFICATION`, `ACTIVE`,
  `SUSPENDED`, `DEACTIVATED`) says only whether it may authenticate. It never
  encodes participation (`ACADEMY_ACTIVE`-style states are prohibited).
- A valid WOLVSTREET identity may have **no product participation and no
  platform role**. That is the normal state of an ordinary person who has
  only an account. There is no `MEMBER` or other "ordinary user" role: the
  generic `MEMBER` role is **retired** (D-19, revision `38eeed05f0b0`), and
  no product relationship requires one.
- Platform roles are global operator capabilities only (STAFF, MENTOR,
  ADMIN; ADMIN authorises the admin console). They are never product
  memberships, and product participation never needs one.

Each product domain owns its own participant record and its own link to the
identity:

```text
UserAccount
   ├── Academy participant   AcademyParticipant (Academy-owned, implemented in Phase 3; Academy spec §12)
   ├── Lab member            future Lab-owned record       (Lab spec §9)
   ├── Floor participant     future Floor-owned record     (not specified)
   └── Mind relationship     future Mind-owned record      (not specified)
```

The identity is shared across the ecosystem (one person → one identity →
many environment relationships, D-01): there is no AcademyAccount,
LabAccount, FloorAccount or MindAccount, and Academy, Lab, Floor and Mind
relationships are never represented as separate accounts. A product workflow that needs a new identity (for
example Academy event registration) acquires a WOLVSTREET `UserAccount`
through the identity domain first. Only then does the product create its own
record (`UserAccount` → `AcademyParticipant` → `AcademyRegistration`; later
`UserAccount` → Lab membership, `UserAccount` → Floor access).

There is deliberately **no generic `ProductMembership` table**. Academy, Lab,
Floor and Mind have different lifecycles, admission rules, billing and terms;
a shared table would either be too thin to be useful or would couple their
rules.

## Convention for a new domain

- The domain's participant table carries a `user_id → useraccount.id` foreign
  key, unique if the domain allows one participant record per person. No
  cascade: identities are suspended or deactivated, not deleted (D-19;
  deletion is deferred).
- The record is created only by an explicit action of that domain (for
  example an Academy registration or a Lab admission), never implicitly by
  account creation, a role grant, or activity in another product.
- The domain's own service resolves the identity, and its own access module
  (layer 3 in [authorization-boundaries.md](authorization-boundaries.md))
  authorises participant-facing requests.
- A domain never reads another product's participant records to decide its own
  membership, access, billing or pricing. In particular the Lab never reads
  Academy data (`test_lab_modules_never_import_academy_modules`).
- Identities are provisioned only through the identity domain: by an
  operator (`create_user`, which grants exactly the roles it is given, none
  by default; `create_admin` for ADMIN), or by self-registration within a
  product workflow. Self-registration creates a `PENDING_VERIFICATION`
  identity with **no role and no product record**; the product creates its
  own record later, by its own explicit action, once the identity is
  `ACTIVE`. The registration and verification lifecycle itself belongs to
  the identity domain (Layer 1 D-06, D-17, D-20, D-47 to D-53), not to this
  boundary; see [identity-and-authentication.md](identity-and-authentication.md).
  How Lab members are admitted remains Lab LOQ-8.

The identity layer (`app/models/identity.py`, `app/services/identity.py`,
`app/core/deps.py`, `app/api/routes/auth.py`) must not import or query product
records. Tests
(`test_identity_and_platform_authorisation_depend_only_on_the_identity_layer`,
`test_identity_layer_does_not_reference_product_participation`) guard this.

## Current state (2026-10-06)

- **Academy (IMPLEMENTED V2, Phase 3):** `AcademyParticipant`
  (`app/models/academy.py`) is the Academy-owned participant record, keyed
  by `user_id` and created by the participant's first Academy registration
  (`app/services/academy_participants.py`). It has its own status, separate
  from the identity's. Academy access questions are answered by
  `app/core/academy_access.py` over that record; platform roles, Lab and
  Floor are never consulted. An ADMIN registering someone on their behalf is
  refused unless the identity is `ACTIVE` (Layer 1 C-12).
- **Lab, Floor, Mind:** no participant record exists yet.

**LEGACY / RETIRED.** The legacy mechanism this note used to describe — the Academy `Student` table,
its nullable unique `student.user_id` link (migration `b8d3e6f1a2c5`), the
email-based backfill, `app/services/academy_participants.py` and
`python -m app.scripts.reconcile_student_identities` — was **retired completely**
in the Phase 2 Task 10 clean-slate reset
([WOLVSTREET_PreProduction_Clean_Slate_Decisions.md](WOLVSTREET_PreProduction_Clean_Slate_Decisions.md) D4).
WOLVSTREET is pre-production, so no `Student` rows were preserved, reconciled
or migrated, and no V2 participant links to them. Git history is the only
record of that implementation.
