# Identity → Product Participant Boundary

Technical note, established in Phase 2 Task 03 and rewritten in Phase 2
Task 10. Product intent lives in
[WOLVSTREET_Product_Architecture_v2.md](WOLVSTREET_Product_Architecture_v2.md);
identity itself is described in
[identity-and-authentication.md](identity-and-authentication.md).

## Rule

```text
UserAccount = canonical WOLVSTREET identity     (who is this person, how do they sign in)
Product participation ≠ identity
Product participation is owned by the corresponding product domain
```

An identity never implies participation in any product, and a product
participant record never grants a role. Each product domain owns its own
participant record and its own link to the identity:

```text
UserAccount
   ├── Academy participant   future Academy-owned record   (Academy spec §12; next task)
   ├── Lab member            future Lab-owned record       (Lab spec §9)
   ├── Floor participant     future Floor-owned record     (not specified)
   └── Mind relationship     future Mind-owned record      (not specified)
```

The identity is shared across the ecosystem: there is no AcademyAccount,
LabAccount or FloorAccount. A product workflow that needs a new identity (for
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
  cascade: identities are disabled, not deleted.
- The record is created only by an explicit action of that domain (for
  example an Academy registration or a Lab admission), never implicitly by
  account creation, a role grant, or activity in another product.
- The domain's own service resolves the identity, and its own access module
  (layer 3 in [authorization-boundaries.md](authorization-boundaries.md))
  authorises participant-facing requests.
- A domain never reads another product's participant records to decide its own
  membership, access, billing or pricing. In particular the Lab never reads
  Academy data (`test_lab_modules_never_import_academy_modules`).
- Identities are provisioned through the identity domain
  (`create_user(..., roles=[MEMBER])`, or self-registration within a product
  workflow via `POST /auth/register`, which creates an unverified MEMBER
  identity and no product record; see [identity-and-authentication.md](identity-and-authentication.md)).
  How Lab members are admitted remains Lab LOQ-8.

The identity layer (`app/models/identity.py`, `app/services/identity.py`,
`app/core/deps.py`, `app/api/routes/auth.py`) must not import or query product
records. Tests
(`test_identity_and_platform_authorisation_depend_only_on_the_identity_layer`,
`test_identity_layer_does_not_reference_product_participation`) guard this.

## Current state (after Task 10)

No product participant record exists. The schema holds only `useraccount` and
`userrole` (V2 foundation baseline `67d220efa493`).

The legacy mechanism this note used to describe — the Academy `Student` table,
its nullable unique `student.user_id` link (migration `b8d3e6f1a2c5`), the
email-based backfill, `app/services/academy_participants.py` and
`python -m app.scripts.reconcile_student_identities` — was **retired completely**
in the Phase 2 Task 10 clean-slate reset
([WOLVSTREET_PreProduction_Clean_Slate_Decisions.md](WOLVSTREET_PreProduction_Clean_Slate_Decisions.md) D4).
WOLVSTREET is pre-production, so no `Student` rows were preserved, reconciled
or migrated, and no V2 participant links to them. Git history is the only
record of that implementation.
