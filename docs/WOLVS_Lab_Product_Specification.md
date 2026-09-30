# WOLVS Lab — Product Specification (V1)

**Status:** Product/domain specification — Phase 2, Task 06
**Derives from:** [WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md](WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md) (source of truth, v2.1)
**Sibling specification:** [WOLVS_Academy_Product_Specification.md](WOLVS_Academy_Product_Specification.md)
**Related:** [identity-and-authentication.md](identity-and-authentication.md),
[identity-product-participant-boundary.md](identity-product-participant-boundary.md),
[authorization-boundaries.md](authorization-boundaries.md),
[product-write-path-policy.md](archive/product-write-path-policy.md),
[legacy-evaluation-reward-archive.md](archive/legacy-evaluation-reward-archive.md)
**Baseline inspected:** `dev` at `44c25ee` (after Phase 2 Tasks 01–05)

> This is a specification, not an implementation. It defines what WOLVS Lab V1
> is, who uses it, what it owns, its concepts, lifecycles and business rules,
> and what happens to the existing Lab code. Database design, API contracts,
> billing redesign and the legacy migration are separate follow-up tasks
> (§33). Nothing in this document changes production behaviour.

> **Canonical boundary (2026-09-30).** This specification derives from Product
> Architecture **v2.1**. The current implementation is the v2 backend and the
> C3 frontend foundation. "V1" here means the first release scope of this v2
> product, not the retired legacy architecture. Sections that map legacy code
> or legacy frontend files (KEEP / REPLACE / RETIRE tables, conflict lists)
> are historical: that code and frontend have been removed, and links to
> legacy documents point into [docs/archive/](archive/README.md), which is not
> a source of truth.

> **Clean-slate amendment (Phase 2, Task 09).** WOLVSTREET is pre-production and
> V2 is authoritative. Per
> [WOLVSTREET_PreProduction_Clean_Slate_Decisions.md](WOLVSTREET_PreProduction_Clean_Slate_Decisions.md),
> the legacy Lab implementation is **retired completely**, together with any
> dependency on `Student`/Academy `Enrollment`. That covers Lab-as-`Enrollment`,
> Academy-based eligibility, `Subscription`, the legacy billing activation flow,
> funded-provider framing and evaluation/reward. Nothing is migrated,
> re-anchored or preserved for compatibility. The V2 Lab product behaviour in
> §2–§28 and §30–§31 is unchanged. Where §6, §24, §28, §29, §31 and §33
> originally described preserving or re-anchoring legacy code or rows, the
> amended wording applies.

### How to read decision labels

Same convention as the Academy specification:

| Tag | Meaning |
|---|---|
| **[v2]** | Established by Product Architecture v2. Not open for re-decision here. |
| **[repo]** | Established by committed Phase 2 decisions / code (Tasks 01–05). |
| **[assumption]** | A product/implementation assumption made by this spec. Can be changed in review without contradicting v2. |
| **[open]** | A genuinely unresolved decision, listed in §31 as an `OPEN QUESTION` with a recommended default so engineering is not blocked. The default is a working direction, not a settled rule; it must be confirmed by a human/product decision. |

Business rules are numbered **LB-n** (§28). Open questions are numbered **LOQ-n** (§31).

---

## 1. Purpose

1. Turn v2's Lab vision (§8–§25) into a precise product/domain contract a later
   task can turn into a database model and API without inventing product
   requirements.
2. Establish Lab as an **independent product domain** that owns its own
   membership, keyed to canonical identity (`UserAccount`), with **no dependency
   on Academy**.
3. Define V1 narrowly: membership, onboarding, diagnostic, development profile,
   curriculum, practice, assignments, journal, calendar, cohorts, instructor
   feedback and milestones. **[v2 §25, §45]**
4. Map every existing Lab-related component (§29, amended in Task 09 to
   KEEP / REPLACE / RETIRE / FUTURE under the clean-slate decisions), including the legacy
   Academy-based eligibility rule.

---

## 2. Product Definition

**WOLVS Lab is WOLVSTREET's primary paid professional trader-development
platform.** **[v2 §8]**

Core question Lab answers: **"Can I actually develop the capability to operate
professionally?"** — in contrast to Academy's "What should I learn?". **[v2 §1, §8]**

Lab exists to help a member develop, over sustained participation:

- market understanding
- decision-making
- a defined trading process and methodology
- risk discipline and position-sizing discipline
- execution discipline
- journaling and review habits
- consistency and behavioural awareness
- professional trading behaviour, including the ability to evaluate their own
  decisions **[v2 §10]**

Philosophy: **Build capability, not dependency.** **[v2 §2]** Lab measures
**development, not consumption**. **[v2 §10, §55]**

### 2.1 What Lab V1 is, concretely

A members-only development workspace. A person with a WOLVSTREET account becomes
a Lab member, completes a short **onboarding**, submits an initial
**diagnostic** that an instructor reviews to establish a **development
baseline**, and then works through a structured **curriculum** of modules and
lessons, **practice** exercises, and instructor-reviewed **assignments**. The
member keeps a structured **journal**, sees upcoming Lab sessions and reviews on
a **calendar**, may belong to a **cohort**, receives **instructor feedback**,
and demonstrates **milestones** that are recorded in their **development
profile**. WOLVSTREET staff run content and operations from the existing admin
console; assigned mentors review members' work.

### 2.2 What Lab is not

Lab is not, and must not be positioned or built as **[v2 §9, §41]**:

| Lab is NOT | Consequence for the domain |
|---|---|
| a signal service | No entity or feed carries directional calls ("buy X now"). Instructors review process, never issue trades. |
| a brokerage | No custody, no client money, no order routing, no brokerage account records. |
| a prop firm / funded-account provider | No evaluations, challenges, account sizes, pass/fail funding decisions, or evaluation fees. |
| a payout service | No payout, reward, profit-share or disbursement concept. |
| a guaranteed-income programme | No outcome guarantees in product copy, milestones or reporting. |
| a trade-copying service | No mirroring, no shared positions, no follow-a-trader feature. |
| a managed-account service | WOLVSTREET never operates a member's account or holds credentials. |
| an investment advisory product | No personalised security selection or investment recommendations. |
| a P&L screenshot / lifestyle product | No P&L showcase, leaderboards, or publicised results. |
| a replacement for professional financial advice | Copy states this; nothing in Lab is financial advice. |
| "Academy, but paid" | Lab has its own domain (development loop, diagnostic, profile, practice, review), not a paid event catalogue. **[v2 §8]** |

The current public Lab page and legacy Lab docs position Lab as "funded trader
preparation" and "payout readiness" for Academy students. That positioning is
superseded by v2 and this spec (§32, C2).

---

## 3. Product Principles

| # | Principle | Concrete meaning | Source |
|---|---|---|---|
| P1 | **Build capability, not dependency.** | Features develop the member's own judgement; nothing tells them what trade to take; Lab develops increasing member independence rather than dependency on instructors, while supporting the instructor/mentor involvement the development model calls for. | [v2 §2, §41.4] |
| P2 | **Development over entertainment.** | No engagement mechanics whose purpose is time-on-site. | [v2 §41.5] |
| P3 | **Process over P&L.** | Development is measured by process evidence (plans, risk adherence, reviews), never by money made. V1 stores no currency P&L. | [v2 §20, §24] |
| P4 | **Risk awareness over profit promises.** | Risk is a first-class capability area; no guarantees anywhere. | [v2 §9, §41.2] |
| P5 | **Independent Lab domain.** | Lab owns its membership keyed to `UserAccount`; it reads no Academy table. | [repo; v2 §28] |
| P6 | **Explicit product boundaries.** | Any cross-product relationship is an explicit, recorded decision, never a side effect. | [repo] |
| P7 | **Professional workflow over gamification.** | No XP, badges, streaks, confetti, public rankings. | [v2 §41.5, §49] |
| P8 | **Historical records are preserved.** | Lab records are ended/archived/retracted, not hard-deleted (journal deletion is the member-privacy exception, LOQ-12). | [repo pattern] |
| P9 | **V1 remains intentionally simple.** | Fewer entities with precise rules beat a generic platform. | [v2 §44, §47] |
| P10 | **Future sophistication must not leak into today's schema.** | No market-data, instrument-master, virtual-account, order or simulation tables in V1. | [v2 §44] |

---

## 4. Lab in the WOLVSTREET Ecosystem

```text
WOLVSTREET
│
├── Academy        Education / Learn                 free, open, events
│
├── Lab            Development / Develop             paid membership  ◀── this spec
│
├── Floor          Environment / Practice            future
│
├── Desk           Proprietary Operations / Operate  internal
│
├── Intelligence   Financial Intelligence / Understand  future, separate premium product
│
└── Mind           Human Performance / Sustain       future
```
**[v2 §1, §38, §57]**

> **Alignment note (Product Architecture v2.1, 2026-09-30).** Desk is now
> "WOLVSTREET Desk", an internal proprietary quantitative research and trading
> operation, and Intelligence is an internal-first intelligence layer rather
> than a separate premium product (v2 §30, §31). Lab V1 behaviour and the
> boundary rules below are unchanged. v2 §37 records a Mind hypothesis of
> complementary sessions/credits possibly attached to Lab membership; that
> is an **open product decision** (v2 §65 PD-1), not adopted. **The current
> rule stands:** joining Lab creates no Mind relationship ("Lab grants Mind?"
> below; LB-22). Only a recorded product decision can change it.

Lab is **one independent product domain**. v2's "Academy → Lab → Floor" is a
progression of increasing depth that people *may* follow; it is not a funnel of
entitlements. **[v2 §39, §40]**

### 4.1 Boundary rules

| Relationship | Rule | Tag |
|---|---|---|
| Lab requires Academy? | **No.** No Academy participant record, legacy `Student`, registration, attendance, enrollment or completion is required to join or use Lab. | [v2 §28; repo] |
| Academy grants Lab? | **No.** Academy participation or completion never creates, pre-fills, discounts or changes Lab membership. | [v2 §7; Academy BR-35] |
| Lab grants Academy? | **No.** Lab membership never creates or changes Academy participation. Lab members use Academy like anyone else. | [assumption] |
| Lab mutates Academy? | **No.** Lab never writes Academy tables. | [assumption] |
| Lab reads Academy? | **No, in V1.** A member may *self-report* prior learning (including Academy) in onboarding as free text. Displaying verified Academy history inside Lab would need an explicit Academy read service and a recorded decision, and must never become eligibility (LOQ-18). | [assumption; Academy §20] |
| Lab grants Floor? | **No.** Joining Lab, demonstrating milestones or long tenure creates no Floor access or eligibility. Floor eligibility is a future Floor decision. | [v2 §28] |
| Lab grants Mind? | **No.** Lab may, in future, show a neutral link to Mind. It never creates a Mind relationship or shares Lab data with Mind. | [assumption] |
| Lab ↔ Intelligence / Desk | None in V1. Intelligence is not "the next level" of Lab; Desk is internal. Lab performance is not a Desk hiring pipeline in the product. | [v2 §1, §30] |

### 4.2 Dependency direction

```text
Lab      ──depends on──▶ Identity (UserAccount id, ACTIVE status)
Lab      ──depends on──▶ Auth dependencies (get_current_user, require_role, get_current_admin)
Lab      ──depends on──▶ Lab commercial/billing sub-domain (entitlement periods) — Lab-owned
Lab      ──(must not)──▶ Academy, Floor, Mind, Intelligence, Desk
Academy  ──(must not)──▶ Lab
Identity ──(must not)──▶ Lab        (already enforced by Task 03/04 import-boundary tests)
```

The permitted shape is `UserAccount → Lab member`. The forbidden shape is
`UserAccount → Student/Academy participant → Lab`. **[repo]**

---

## 5. Identity, Membership, Authorisation and Other States Are Different Things

Lab touches six concepts that must never be collapsed into one field:

| Concept | Question it answers | Owner | Where it lives |
|---|---|---|---|
| **Identity** | Who is this person; can they sign in? | Identity domain | `UserAccount` (`ACTIVE`/`DISABLED`) **[repo]** |
| **Authorisation** | What platform capabilities does this identity hold? | Platform | `UserRole` (`MEMBER`/`STAFF`/`MENTOR`/`ADMIN`) **[repo]** |
| **Lab membership** | Is this identity a Lab member, and is the membership currently in force? | Lab | Lab member record + entitlement periods (§9) |
| **Cohort assignment** | Which operational group is the member in right now? | Lab | Cohort membership (§20) — optional, separate from membership |
| **Onboarding state** | Has the member supplied their starting context? | Lab | Onboarding record (§10) |
| **Development state** | Where does the member stand in each capability area? | Lab | Development profile (§12) |

Consequences:

- The `MEMBER` platform role is **not** Lab membership. A Lab member does not
  need the `MEMBER` role for Lab, and holding it grants nothing in Lab. **[repo]**
- `ADMIN` is not a Lab member unless a Lab member record exists for them. **[repo]**
- `MENTOR` is a platform role; being a mentor *for a specific member* is a
  Lab-domain assignment (§21). **[repo; assumption]**
- Being in a cohort does not make someone a member; being a member does not
  require a cohort. **[task brief; assumption]**
- Onboarding and development state never grant or revoke access.

There is **no generic `ProductMembership`** abstraction and no shared
participation table. Lab owns its own membership lifecycle. **[repo]**

---

## 6. Commercial Model

| Point | Statement | Tag |
|---|---|---|
| Lab is paid | Lab is WOLVSTREET's primary paid development product. | [v2 §8, §9] |
| Price | **₹4,999/month is a commercial hypothesis**, not a final or immutable rule. | [v2 §9] |
| What the fee buys | Structured development infrastructure, instruction, practice, feedback and progression. It never buys capital, a funded account, signals, payouts or outcomes. | [v2 §9] |
| Domain separation | The **membership lifecycle** (§9) depends only on *entitlement periods*. How an entitlement period is paid for (price, currency, billing cycle, gateway, tax) belongs to a Lab-owned commercial/billing sub-domain designed in a separate task. | [assumption] |
| No hard-coded price | No domain rule, schema constraint, or state transition may depend on the literal amount 4,999. Price is configuration that is **snapshotted** onto each billing order at creation. | [assumption] |
| Tiers | V1 has one membership offering. Tiers are LOQ-15 and must not be modelled speculatively. | [open] |

**Current conflict:** the legacy implementation hard-codes the price in a
database check constraint (`ck_billingorder_purpose_amount`: Lab orders must
equal `4999.00`), in `core/lab_policy.py`, in product/enrollment validation, and
in the frontend. That legacy implementation is retired (§29, §32 C3). Its rows
are development/test data and are not preserved (Clean-Slate D1).

The V2 Lab billing design **requires these behaviours**, which the legacy design
demonstrated well:

- trusted, purpose-aware billing orders;
- exact-decimal amounts;
- one settlement per order;
- idempotent webhook handling;
- immutable half-open paid entitlement periods `[starts_at, ends_at)`;
- calendar-month clamping;
- early renewal from the paid end;
- no back-filling of unpaid gaps;
- cancellation at period end without refund;
- dry-run/apply reconciliation.

They are rebuilt in the V2 Lab domain. The legacy code and tables are not
reused (Clean-Slate D6), and the payment provider is chosen after the billing
model (Clean-Slate D10). **[v2 requirement; repo evidence]** Tax/GST, invoices, refunds and
automatic recurring charges remain unresolved (LOQ-1). **[repo; open]**

---

## 7. Users and Roles

| Persona | Identity | Platform role | Lab-domain relationship | V1 |
|---|---|---|---|---|
| **Prospective member** | May or may not have a `UserAccount` | any | none (may exist as a `Lead` with `interested_in = lab`) | CRM only |
| **Lab member** | ACTIVE `UserAccount` | irrelevant | Lab member record | Yes |
| **Lab instructor / mentor** | ACTIVE `UserAccount` | `MENTOR` | instructor assignment to a cohort or member (§21) | Yes |
| **Lab operations / admin** | ACTIVE `UserAccount` | `ADMIN` | none required | Yes |
| **Staff (non-admin)** | ACTIVE `UserAccount` | `STAFF` | — | Not in V1 (LOQ-20) |

**No new platform role is introduced for Lab.** **[repo; task brief]**
"Lab member" and "assigned instructor" are Lab-domain relationships.

---

## 8. The Lab Development Loop and Capability Framework

### 8.1 The loop (central to the product)

```text
Learn          understand a concept                     Lesson
  ↓
Understand     work through examples                    Lesson (worked examples) + knowledge checks
  ↓
Practice       self-directed, formative, repeatable     Practice exercise → practice attempt
  ↓
Apply          structured work against a brief          Assignment → submission; journal entries on own decisions
  ↓
Review         compare against the framework            Instructor feedback; member's own journal reviews
  ↓
Demonstrate    evidence of capability                   Milestone demonstrated → development profile updated
  ↓
Repeat / advance                                        Profile focus changes; next module / milestone
```
**[v2 §10, §12]**

Every V1 concept exists to serve one stage of this loop. A concept that does not
serve the loop is not V1.

Lab builds increasing member independence rather than dependency on
instructors **[P1]**. Instructor feedback, mentoring and reviews remain core
to Lab; the following keep them from becoming a dependency:

- Practice gives immediate, automatic feedback where answers are objective, so
  learning does not wait for an instructor.
- Members review their own journal entries (`REVIEW` entries, §18) before and
  independently of instructor review.
- Milestones in the *Review and Improvement* capability area specifically
  demonstrate that the member can evaluate their own decisions.
- Instructor feedback reviews reasoning and process; it never supplies the
  "right trade".

### 8.2 Capability areas

A single, fixed list of **capability areas** is shared by the diagnostic,
development profile, curriculum modules and milestones, so they speak the same
language. It is derived from v2's Development Framework (§11) and the
diagnostic dimensions (§13).

| Capability area | Covers | v2 source |
|---|---|---|
| `MARKET_FOUNDATIONS` | instruments, participants, price formation, liquidity, leverage, margin, mechanics | Stage 1 |
| `MARKET_ANALYSIS` | market structure, technical analysis, macro context, volatility, regime | Stage 2 |
| `RISK_MANAGEMENT` | risk per trade, position sizing, stops, risk/reward, drawdown, exposure, correlation | Stage 3 |
| `STRATEGY_AND_PLANNING` | hypotheses, setup definition, entry/exit/invalidation, trade planning, documentation | Stage 4 (+ Stage 5 planning) |
| `EXECUTION` | execution mechanics, order types, slippage, timing, execution discipline | Stage 5 |
| `PSYCHOLOGY_AND_DISCIPLINE` | emotional decisions, loss handling, overtrading, revenge trading, process adherence | Stage 6 |
| `JOURNALING` | consistent, honest, structured records | Stage 7 |
| `REVIEW_AND_IMPROVEMENT` | post-trade and periodic review, methodology refinement, self-evaluation | Stage 7 |

- The list is product-defined reference data. Whether it is an enum or a small
  managed table is a design-task decision; adding/renaming areas is a product
  change. **[assumption]**
- "Psychology" here is trading behaviour and process, not clinical mental
  health, which belongs to Mind. **[v2 §37]**

### 8.3 Development levels

Per capability area, a member's current state is one qualitative level:

| Level | Meaning |
|---|---|
| `NOT_ASSESSED` | No assessment recorded yet (default). |
| `FOUNDATIONAL` | Needs the fundamentals of this area. |
| `DEVELOPING` | Understands the area; application is inconsistent. |
| `ESTABLISHED` | Applies the area consistently in practice and review. |

- Levels are **qualitative judgements with a written rationale**, not scores.
  There is no composite score, percentile, rank or "trader IQ". **[v2 §13]**
- Level names are **[assumption]**; the number and naming of levels is LOQ-4.

---

## 9. Membership

### 9.1 The Lab member record

A **Lab member record** is the Lab-owned record meaning "this identity is (or
has been) a WOLVS Lab member". **[repo direction: identity-product-participant-boundary.md "Future direction" §3]**

| Attribute | Rule | Tag |
|---|---|---|
| `id` | UUID; the Lab-domain identifier all Lab records hang off | [assumption] |
| `user_id` | Required, **unique**, FK → `useraccount.id`. One Lab member record per identity, for life | [repo convention] |
| `status` | §9.3 | [assumption] |
| `cancel_at_period_end` | Boolean: member/admin has scheduled the membership to end when the current entitlement ends | [repo pattern] |
| `admitted_at`, `admitted_by` | When/who created the record | [assumption] |
| `first_activated_at` | First time the member became `ACTIVE`; never changes | [assumption] |
| `ended_at`, `end_reason` | Latest end: `CANCELLED` \| `EXPIRED` \| `TERMINATED` \| `WITHDRAWN_BEFORE_START` | [assumption] |
| `suspended_at`, `suspended_by`, `suspension_reason` | When `SUSPENDED` | [assumption] |
| `agreement_version_accepted`, `agreement_accepted_at` | Current accepted Lab membership agreement (mechanism LOQ-2) | [repo pattern; open] |
| `timezone` | Member's IANA display timezone (default `Asia/Kolkata`) | [assumption] |
| `created_at`, `updated_at` | Server | [repo pattern] |

**Not stored:** name, email, password, roles, account status — read from
`UserAccount`. **Never stored:** price, fee, Academy status, Student id. **[repo]**

A reactivated member keeps the **same** record, so their journal, profile,
milestones and history continue (§9.7). **[assumption]**

### 9.2 Entitlement periods

Access is not granted by a status field alone. It is granted by an
**entitlement period**: an immutable, half-open time interval
`[starts_at, ends_at)` during which the member is entitled to Lab. **[repo pattern: MembershipPeriod]**

| Attribute | Rule |
|---|---|
| `member_id` | Required |
| `starts_at`, `ends_at` | UTC; `ends_at > starts_at`; periods of one member never overlap |
| `source` | `PAID` (created by settlement of a Lab billing order) \| `GRANTED` (admin complimentary grant, reason required; LOQ-3) |
| `source_ref` | Billing order id for `PAID`; admin id + reason for `GRANTED` |
| `created_at` | Server |

- Periods are append-only. They are never shortened, edited or deleted by
  ordinary operations. A correction (e.g. a refund decided outside the system)
  is an explicit, audited admin action designed by the billing task. **[repo pattern]**
- "Current entitlement" = a period with `starts_at <= now < ends_at`.
- At most one future period may exist ahead of the current one. **[repo]**
- Price and billing cycle are *not* attributes of a period; the billing order
  that created it carries its own amount snapshot. **[§6]**

### 9.3 Membership lifecycle

```text
                      activate (agreement accepted + current entitlement begins)
   (admit) ──▶ PENDING ─────────────────────────────────────▶ ACTIVE ◀──────────────┐
                 │                                             │  │                 │
                 │ withdraw before start                       │  │ entitlement ends │ new entitlement
                 ▼                                             │  │ (no cancellation │ begins
               ENDED ◀──── cancellation effective at period end┘  │  scheduled)      │
                 ▲   ◀──── admin terminate (immediate) ───────────┤                  │
                 │                                                ▼                  │
                 │   ◀──── admin close / lapse limit (LOQ-5) ─── LAPSED ─────────────┘
                 │
                 └── reactivate (same record) ──▶ PENDING

   ACTIVE or LAPSED ──suspend──▶ SUSPENDED ──reinstate──▶ ACTIVE (if current entitlement) else LAPSED
   SUSPENDED ──terminate──▶ ENDED
```

The lifecycle records two different facts, and they must not be merged:

- **Membership status** (`status`): the *current* state of the Lab membership
  relationship. It is one of the five values below.
- **End reason** (`end_reason`): *why* a membership was closed. It is set only
  when the status becomes `ENDED`: `CANCELLED` \| `EXPIRED` \| `TERMINATED` \|
  `WITHDRAWN_BEFORE_START` (§9.1). It is never a status in its own right.

| Status | Meaning | Member access (§23) |
|---|---|---|
| `PENDING` | The membership relationship exists (admitted) but has not yet become active: the agreement and/or first entitlement is outstanding. | Membership status, agreement, onboarding only |
| `ACTIVE` | The member **currently has Lab access**: the relationship is in force **and** a current entitlement period exists. | Full Lab member functionality |
| `LAPSED` | The membership relationship remains valid (not closed), but there is **currently no active entitlement** (e.g. unpaid renewal). | Read-only own records (LOQ-6) |
| `SUSPENDED` | Access has been **intentionally suspended by an authorised operator** (admin), e.g. for conduct, regardless of entitlement. The relationship is not closed. | Membership status page only |
| `ENDED` | The membership relationship itself has been **deliberately closed**; `end_reason` records why. History retained. | Read-only own records (LOQ-6) |

**Cancellation is not termination.** Scheduling cancellation sets the
`cancel_at_period_end` flag on an `ACTIVE` member; the status stays `ACTIVE`
and access continues until the current entitlement period ends. Only then does
reconciliation move the member to `ENDED` with `end_reason = CANCELLED` (§9.5).
Termination is a separate, immediate admin action that moves the member to
`ENDED` with `end_reason = TERMINATED` (§9.6). Likewise, `LAPSED` (no current
entitlement) is not `ENDED` with `end_reason = EXPIRED`; the latter only
happens when the relationship is closed — by an admin, or by a lapse limit if
LOQ-5 adopts one.

Rules:

- `ACTIVE` access checks **both** the status and the existence of a current
  entitlement period. A stale `ACTIVE` status with no current period grants
  nothing. **[repo pattern: "Enrollment status alone never grants access"]**
- Time-driven transitions (`ACTIVE → LAPSED`, cancellation taking effect,
  future period starting) are applied by an idempotent, dry-run-first
  **reconciliation** operation run by operators/deployment, not by an
  in-process scheduler. **[repo pattern]**
- Every transition records actor (or `SYSTEM_RECONCILIATION`), time, previous
  and next state and reason in an append-only **Lab membership event log**. **[repo pattern: AcademyLifecycleEvent]**
- Pause is **not** a V1 state (LOQ-7).

### 9.4 How someone becomes a member (admission)

V1 default **[assumption; LOQ-8]**:

1. A prospective member enquires or is otherwise identified. Enquiry handling
   is CRM, not membership. (The legacy public `POST /leads` and admission
   appointments were retired in Task 10; today enquiries arrive through a
   temporary email fallback, and any future neutral enquiry capability is open,
   Clean-Slate D7.) **[repo; open]**
2. An admin admits them by creating a Lab member record for an **existing
   `UserAccount`** (accounts are invite-only today; public self-signup is an
   identity-domain decision shared with Academy OQ-1). Status: `PENDING`.
3. No Academy check, legacy `Student`, enrollment, readiness screening result or
   cohort is required. **[v2 §28; task brief]**
4. The member accepts the current Lab membership agreement / risk
   acknowledgement (§9.8).
5. A first entitlement period begins (payment settled or grant). The member
   becomes `ACTIVE`.

Whether admission becomes self-serve (join-and-pay) or remains
application-based with selection criteria is LOQ-8. The lifecycle above
supports both: self-serve would create the `PENDING` record on the member's own
action.

### 9.5 Cancellation

- Member-initiated (if self-service is enabled, LOQ-8) or admin-initiated.
- Default and only V1 member cancellation: **at period end**. Sets
  `cancel_at_period_end = true`; access continues until the current period ends;
  any unpaid pending renewal order is cancelled; no refund is created. **[repo pattern]**
- Undo is allowed while the current period is still running. **[repo pattern]**
- When the period ends, reconciliation moves the member to `ENDED`
  (`end_reason = CANCELLED`).
- A paid future period that already exists is not deleted by cancellation;
  whether scheduling cancellation is allowed at all in that case, and what
  happens to the paid period, is decided in the billing task. **[repo; open → LOQ-1]**

### 9.6 Termination

- Admin-only, immediate, reason required (e.g. terms breach).
  `ACTIVE`/`LAPSED`/`SUSPENDED` → `ENDED` (`end_reason = TERMINATED`).
- Termination does not delete or truncate entitlement periods; access stops
  because of the status. Refund handling is outside the system (LOQ-1).

### 9.7 Reactivation

- An `ENDED` member may be reactivated by an admin (or self-service, LOQ-8):
  the **same** record returns to `PENDING`, then `ACTIVE` when agreement and a
  new entitlement are in place. **[assumption]**
- A `LAPSED` member becomes `ACTIVE` again simply when a new entitlement period
  begins (renewal after expiry starts at settlement; the unpaid gap is never
  back-filled). **[repo pattern]**
- On reactivation all prior records (journal, profile, milestones, feedback,
  submissions, diagnostic) remain and are visible again. The prior cohort
  membership stays closed; cohort placement is a new decision.
- Whether a new diagnostic is required after a long absence is LOQ-9.

### 9.8 Agreement and risk acknowledgement

- Before first activation (and before reactivation), the member must have
  accepted the **current version** of the Lab membership agreement and risk
  acknowledgement. **[repo: LAB_MEMBERSHIP_AGREEMENT, LAB_RISK_ACKNOWLEDGEMENT; v2 §54]**
- Publishing a new agreement version does not retroactively invalidate an
  existing acceptance in V1. **[repo]**
- The legacy mechanism (admin-verified signed PDF per enrollment) versus a
  versioned click-through acceptance is LOQ-2.
- The legacy risk acknowledgement is titled "Lab Risk & **Third-Party
  Provider** Acknowledgement" — funded-account framing that no longer fits.
  Its text must be rewritten by legal/product for the v2 Lab (§32 C5).

---

## 10. Onboarding

### 10.1 Purpose

Capture the minimum starting context an instructor needs to interpret the
diagnostic and plan development. Onboarding is not an application form, a
suitability assessment for investment, or a financial questionnaire.

### 10.2 Lifecycle

`NOT_STARTED` → `IN_PROGRESS` (any answer saved) → `COMPLETED` (all required
fields present, member confirms). **[assumption]**

- One onboarding record per Lab member. **[assumption]**
- Available from `PENDING` onwards, so a member can prepare before their first
  period begins. **[assumption]**
- After completion the member may update their answers (it is their profile
  context); `completed_at` is kept and each update is timestamped. **[assumption]**
- Onboarding completion is required before the diagnostic can be started. It
  never grants or removes access. **[assumption]**

### 10.3 Fields

| Field | V1 | Notes |
|---|---|---|
| Development goals | **Required** | Multi-select from a short list (e.g. build a process, improve risk discipline, understand markets, prepare for professional work) + optional free text. No income or return targets. |
| Trading experience | **Required** | Band: none / < 1 year / 1–3 years / > 3 years |
| Current trading activity | **Required** | `NOT_TRADING` \| `DEMO_OR_PAPER_ONLY` \| `TRADING_OWN_ACCOUNT` — used to frame instruction, not to judge |
| Markets of interest | **Required** (≥ 1) | Category list: equities, index futures, commodities (incl. gold), forex, other (free text). No instrument master. |
| Weekly availability | **Required** | Band: < 3 h / 3–6 h / 6–10 h / > 10 h |
| Timezone | **Required** | IANA; defaults to `Asia/Kolkata` |
| Current approach | Optional | Free text: "how do you currently make trading decisions?" |
| Prior learning | Optional | Free text, self-reported (may mention WOLVS Academy or anything else). **Not verified and never a gate.** |
| What you want from feedback | Optional | Free text |

### 10.4 Data minimisation (explicitly not collected)

Lab onboarding, and Lab V1 generally, **must not** collect: broker or platform
account numbers, account balances or capital size, income, net worth, bank or
card details, trading-platform or broker credentials, API keys, OTPs, KYC or
government ID documents, account statements, P&L statements or screenshots of
accounts, or health/mental-health information. **[assumption; consistent with the existing Careers/Lab credential-safety copy]**

---

## 11. Diagnostic

### 11.1 Purpose

Establish **where the member currently stands** in each capability area so
development can start from the right place. It is about development state, not
a prediction of profitability, and it produces no single score. **[v2 §13]**

### 11.2 Structure

- A **diagnostic form** is admin-authored content with sections per capability
  area. Forms are **versioned**: once any attempt exists for a version, that
  version's items are immutable; changes create a new version. Exactly one
  version is `PUBLISHED` for new attempts at a time. **[assumption]**
- Item kinds (V1, deliberately small):

| Item kind | Example | Marking |
|---|---|---|
| `SELF_RATING` | "How consistently do you define your risk before entering?" on a 4-point scale with descriptors | none — recorded as self-assessment |
| `KNOWLEDGE_CHECK` | single/multiple choice, or numeric with tolerance ("position size for 1% risk, stop 40 points…") | automatic, correct/incorrect per item |
| `WRITTEN_SCENARIO` | "Describe how you would plan a trade in this situation" (text-described; no chart replay) | none — instructor reads it |

- Automatic marks are **inputs for the reviewing instructor**, not a result.
  No composite or percentage score is computed or shown. **[v2 §13; assumption — LOQ-4]**

### 11.3 Attempt lifecycle

```text
IN_PROGRESS ──submit──▶ SUBMITTED ──instructor review──▶ REVIEWED
```

| State | Member | Instructor/admin |
|---|---|---|
| `IN_PROGRESS` | Edits answers (saved) | Not visible |
| `SUBMITTED` | Read-only; sees own answers | Assigned instructors and admins can read |
| `REVIEWED` | Sees own answers, correct answers for knowledge items, the baseline levels and review feedback | Read |

- **One baseline diagnostic per member** in V1. **[assumption]** An admin may
  void an unreviewed attempt (reason required, retained) to let the member
  restart, e.g. after a mistaken submission.
- Re-assessment is done through periodic development reviews (§12), not by
  repeating the diagnostic. A second diagnostic after reactivation is LOQ-9.
- The member can start the curriculum while the diagnostic is outstanding or
  unreviewed; the diagnostic does not gate learning. **[assumption; LOQ-10]**

### 11.4 Review and baseline

- Reviewed by an **assigned instructor** (§21). **[assumption]**
- The review records, for every capability area, a baseline level (§8.3) with a
  short rationale, plus overall written feedback, and optionally an initial
  current focus and first objectives.
- Completing the review **creates the member's initial capability assessments**
  (source `DIAGNOSTIC_REVIEW`) and sets `baseline_established_at` on the
  development profile. Before that, the profile shows "baseline pending".
- The member's self-ratings are shown alongside the instructor baseline; they
  never overwrite it.

---

## 12. Development Profile

### 12.1 Purpose

The development profile is the member's **capability record and development
plan**: where they stand, what they are working on, what they have
demonstrated, and how that has changed over time. It is v2's "Personal
Development Plan" and "Development" screen. **[v2 §14, §16]**

It is about capability. It contains **no** financial performance, portfolio,
brokerage account, P&L, balances, win rate or trading-account credentials. **[task brief; P3]**

### 12.2 Contents

| Component | Definition | Written by | Tag |
|---|---|---|---|
| **Capability assessments** | Append-only records: area, level, rationale, source (`DIAGNOSTIC_REVIEW` \| `PERIODIC_REVIEW` \| `MILESTONE` \| `INSTRUCTOR_OBSERVATION`), optional evidence references, author, time | Assigned instructor | [assumption] |
| **Current level per area** | Derived: the latest non-retracted assessment per area; `NOT_ASSESSED` if none | derived | [assumption] |
| **Strengths / development areas** | Derived from current levels (`ESTABLISHED` → strength; `FOUNDATIONAL`/`DEVELOPING` → development area) | derived | [assumption] |
| **Current focus** | Up to 3 capability areas and optionally one milestone the member is working toward now | Assigned instructor (member sees it) | [assumption] |
| **Objectives** | Short, concrete development objectives: text, optional area, optional target date, status `OPEN` \| `ACHIEVED` \| `DROPPED` | Member or assigned instructor | [assumption] |
| **Instructor observations** | Instructor feedback whose subject is the profile (§21), including periodic reviews | Assigned instructor | [assumption] |
| **Milestones** | The member's milestone records (§17) | see §17 | [assumption] |
| **Timeline** | Derived chronological view of assessments, reviews, milestones and focus changes | derived | [assumption] |

- One development profile per Lab member, created with the member record. **[assumption]**
- The member **cannot** set their own capability levels; they express
  self-assessment through the diagnostic self-ratings, objectives and journal
  `REVIEW` entries. **[assumption]**
- Changes are never overwrites: a new assessment supersedes the previous one
  for "current", and history remains. A mistaken assessment is **retracted**
  (author or admin, reason required), not deleted. **[P8]**

### 12.3 How the profile evolves

1. **Baseline** — diagnostic review creates the first assessment per area.
2. **Periodic development review** — an instructor reviews the member's recent
   work (submissions, shared journal entries, practice) and records a profile
   feedback entry, optionally new assessments, updated focus and objectives.
   Cadence is an open product/operational decision (LOQ-11); the recommended
   direction of at least monthly while `ACTIVE` is not a locked rule.
3. **Milestone demonstration** — when a milestone is demonstrated, the
   instructor may record a new assessment for that area in the same action
   (source `MILESTONE`). It is not automatic. **[assumption]**
4. **Ad-hoc observation** — an instructor may record an assessment at any time
   with a rationale.

"Lab can generate a structured development path" (v2 §14) is realised in V1 by
the instructor-authored focus, objectives and recommended milestones.
Automatically generated plans are Intelligent Development (V3+, §25). **[v2 §25 V5]**

---

## 13. Curriculum

### 13.1 Structure

```text
Curriculum              the Lab Development Framework (V1: exactly one active)
  └── Module            a unit of capability development; tagged with capability area(s)
        ├── Lesson      Learn / Understand content
        │     └── Practice exercise(s)   (§14)
        ├── Practice exercise(s) at module level
        └── Assignment(s)                (§15)
```

Lab does not build a generic LMS: no course marketplace, no SCORM, no
multi-tenant course authoring, no video hosting, no certificates. **[v2 §41.5, §44]**

### 13.2 Entities

| Entity | Key attributes | Tag |
|---|---|---|
| **Curriculum** | title, description, status. V1 has one; the entity exists so a future version or track can be introduced without restructuring. | [assumption] |
| **Module** | curriculum, title, summary, primary capability area (+ optional secondary), `sort_order`, `is_required`, status | [assumption] |
| **Lesson** | module, title, body (rich text / Markdown), optional external media links (video on an established host), optional resources, estimated duration, `sort_order`, `is_required`, status | [assumption] |

### 13.3 Publication, ordering and availability

- Status for curriculum, module, lesson: `DRAFT` → `PUBLISHED` → `ARCHIVED`.
  Only `PUBLISHED` content (with a `PUBLISHED` parent chain) is visible to
  members. **[assumption]**
- `sort_order` defines the **recommended** sequence. V1 does **not** lock
  content behind prerequisites; members can open any published lesson.
  Progression gating is LOQ-10. **[assumption]**
- The same curriculum applies to all members and cohorts. Cohorts pace it with
  calendar items and cohort-scoped assignments, not with separate curricula. **[v2 §17; assumption]**
- A draft never published may be deleted. Anything published is archived, not
  deleted. Archived content disappears from navigation but remains visible in
  the member's history with its progress. **[P8]**
- Content edits are in place and timestamped (`content_revised_at`); editing a
  lesson does not reset anyone's completion. Formal curriculum versioning is
  FUTURE (LOQ-13). **[assumption]**

### 13.4 Lesson progress

- **Lesson progress** is one record per (member, lesson):
  `IN_PROGRESS` (opened) → `COMPLETED` (member marks it complete). Absence of a
  record = not started. **[assumption]**
- Lesson completion is **self-declared consumption**. It is useful for "where am
  I?" and "what next?", and it never by itself changes development levels or
  milestones. **[v2 §10]**
- A member may un-mark completion; the record keeps `first_completed_at`. **[assumption]**

### 13.5 Module progress (derived)

"Module work complete" is **derived**, never stored: all required published
lessons `COMPLETED`, every required practice exercise has at least one
submitted attempt, and every required assignment has an `ACCEPTED` submission.
It is shown as work status, not as a capability claim. **[assumption]**

---

## 14. Practice

### 14.1 Definition

A **practice exercise** lets a member actively work with a concept.
Practice is **self-directed, formative and repeatable**. It does not need an
instructor to be useful. **[v2 §12]**

### 14.2 V1 practice forms

All V1 practice is **text, numbers and static media**:

| Kind (classification) | Example |
|---|---|
| `KNOWLEDGE_CHECK` | Market mechanics, margin, order types |
| `CALCULATION` | Position sizing, risk/reward, leverage, drawdown arithmetic |
| `DECISION_PROMPT` | A text-described situation: "trade / wait — and why?" |
| `PLAN_EXERCISE` | Write a trading plan or setup definition against a template |
| `RISK_EXERCISE` | Define personal risk rules (per-trade, daily loss, shutdown) |
| `REVIEW_EXERCISE` | Review a provided (fictional or historical, text-described) trade record against a framework |
| `WRITTEN_RESPONSE` | Any open reflection prompt |

Items inside an exercise use the same small item-kind set as the diagnostic:
choice, numeric-with-tolerance, and free text. **[assumption]**

A static illustrative image in lesson or exercise content is allowed as media.
Interactive or hidden-future **chart exercises, historical replay, market
simulation, live data or brokerage integration are not V1** (§25). **[v2 §25]**

### 14.3 Practice attempts

- A **practice attempt** is one member's submitted answers to one exercise.
  Unlimited attempts; each is immutable once submitted. **[assumption]**
- Objective items are marked automatically on submission and show the correct
  answer and an explanation immediately.
- Open items are not marked. The member sees model-answer guidance if the
  exercise provides it.
- An assigned instructor may view attempts and may leave feedback (§21), but
  review is optional and never blocks the member.
- Practice results are formative: they are not averaged into a score, not ranked,
  and not shown to other members.

---

## 15. Assignments

### 15.1 Definition

An **assignment** is structured development work: a brief, applied to the
member's own thinking or decisions, submitted, and **reviewed by an
instructor**, with revision until accepted. It is the V1 "Apply" stage. **[v2 §12, §25]**

### 15.2 Assignment attributes

| Attribute | Rule | Tag |
|---|---|---|
| `title`, `instructions` | Required | [assumption] |
| `module_id` | Optional link into the curriculum | [assumption] |
| `capability_areas` | One or more | [assumption] |
| `audience` | `ALL_MEMBERS` \| `COHORT` (one cohort) \| `MEMBER` (one member) | [assumption] |
| `due_at` | Optional UTC instant; typical for `COHORT`/`MEMBER`, usually absent for `ALL_MEMBERS` | [assumption] |
| `is_required` | For module-work status (§13.5) | [assumption] |
| `status` | `DRAFT` → `PUBLISHED` → `ARCHIVED` | [assumption] |
| `created_by` | Admin or (for `MEMBER`/`COHORT` audiences they are assigned to) an assigned instructor | [assumption] |

Reusing the same brief for two cohorts creates two assignment rows (copy), not
a many-to-many issuance model. **[assumption; mirrors Academy §11.2]**

### 15.3 Submission lifecycle

```text
DRAFT ──submit──▶ SUBMITTED ──review──▶ ACCEPTED                 (assignment complete)
                               └──────▶ REVISION_REQUESTED ──▶ member starts a new attempt (DRAFT) ──▶ …
```

- Submissions are per (assignment, member), numbered attempts. At most one
  `DRAFT` at a time. A submitted attempt is **immutable**. **[assumption]**
- Only an **assigned instructor** reviews; the review is an instructor feedback
  entry carrying the outcome `ACCEPTED` or `REVISION_REQUESTED`. **[assumption]**
- Once any attempt is `ACCEPTED`, no further attempts are accepted for that
  assignment. **[assumption]**
- A submitted attempt cannot be withdrawn by the member; they may add a note
  or, after review, submit a new attempt. **[assumption]**
- Late submission (after `due_at`) is **allowed and flagged**; lateness has no
  automatic consequence. **[assumption; LOQ-14]**
- Content: text, links, and references to the member's own journal entries.
  Referencing a private journal entry **shares that entry with the reviewers of
  this submission** after explicit member confirmation (§18.4). File uploads
  depend on the storage decision (LOQ-16).

---

## 16. Four Different Progress Records

These four are deliberately separate records with separate rules. They must not
be collapsed into one generic "progress" table. **[task brief]**

| | Lesson progress | Practice attempt | Assignment submission | Milestone |
|---|---|---|---|---|
| Loop stage | Learn / Understand | Practice | Apply (+ Review) | Demonstrate |
| Who initiates | Member | Member | Assigned by admin/instructor; member submits | Defined by admin; demonstrated by instructor |
| Who judges | Nobody (self-declared) | System (objective items) or nobody | Assigned instructor | Assigned instructor |
| Repeatable | Mark / un-mark | Unlimited | Revise until accepted | Demonstrated once (revocable only by correction) |
| Due date | No | No | Optional | No |
| Changes development level | Never | Never | Never directly | May, via an explicit instructor assessment |
| What "done" means | Member read it | Member tried it | Instructor accepted it | Instructor judged capability demonstrated with evidence |

---

## 17. Milestones

### 17.1 Definition

A **milestone** is a development checkpoint that represents **demonstrated
capability**, not consumed content. **[v2 §14, §55]**

Examples (illustrative content, not a fixed catalogue):

- Personal risk framework defined and applied consistently across recorded trades or exercises
- Trading plan / setup definition documented and used
- Review process established (regular, honest post-trade and periodic reviews)
- Consistent journaling demonstrated over a sustained period
- Position sizing performed correctly against own rules

### 17.2 Entities

| Entity | Attributes | Tag |
|---|---|---|
| **Milestone definition** | title, capability area, description, demonstration criteria (what an instructor must see), evidence guidance, recommended `sort_order`, status `DRAFT`/`PUBLISHED`/`ARCHIVED` | [assumption] |
| **Member milestone** | member, definition, status, evidence references, rationale, demonstrated_by, demonstrated_at | [assumption] |

### 17.3 Member milestone lifecycle

```text
(none) ──▶ IN_PROGRESS ──▶ REVIEW_REQUESTED ──▶ DEMONSTRATED
              ▲                   │                  │
              └── not yet ────────┘                  └── REVOKED (correction only)
```

- `IN_PROGRESS`: set by the member or instructor when it becomes a focus.
- `REVIEW_REQUESTED`: member asks for review, citing evidence.
- `DEMONSTRATED`: recorded **only by an assigned instructor**, with a written
  rationale and at least one evidence reference (an accepted submission, a
  shared journal entry, a practice attempt, or a review session). **[assumption]**
- "Not yet" returns the record to `IN_PROGRESS` with feedback.
- `REVOKED`: admin-only correction of an erroneous demonstration, reason
  required, history kept. Milestones do not expire in V1 (LOQ-17).

### 17.4 What milestones are not

Milestones are not certificates, credentials, badges, points, public
achievements, or rankings; they are never compared between members, never
published, and never make anyone eligible for Floor, Desk, careers, funding or
any other product. **[v2 §41.5, §41.8; task brief]**

---

## 18. Journal

### 18.1 Definition

The **Lab journal** is the member's structured personal record of decisions and
reflections — v2's "development dataset". **[v2 §23]** It is a core
professional-development mechanism, owned by the member.

### 18.2 Journal entry vs trade record vs financial transaction

| Concept | Is it in Lab V1? | Meaning |
|---|---|---|
| **Journal entry** | Yes | A member-authored record: a plan, a trade they took, a review, or an observation. Self-reported, not verified. |
| **Trade record** | Only *as a journal entry of type `TRADE`* | The member's own description of a trade. It is not imported, not reconciled with any broker, not authoritative, and not evidence of real results. |
| **Financial transaction** | **Never** | Money movement, positions, fills, balances, ledger entries. Lab is not a brokerage ledger. **[v2 §22, §41.7]** |

### 18.3 Entry types and fields

Entry types **[assumption]**: `TRADE` (a trade the member took), `PLAN` (a plan
or idea, possibly not taken), `REVIEW` (a session/weekly/periodic self-review),
`NOTE` (a process or behavioural observation).

| Field | Types | V1 | Notes |
|---|---|---|---|
| `occurred_at` (+ timezone) | all | Required | When the trade/plan/review happened; distinct from `created_at` |
| `market_category` | TRADE, PLAN | Required for TRADE | Same category list as onboarding |
| `instrument` | TRADE, PLAN | Required for TRADE | Free text (e.g. "XAUUSD"). No instrument master table. |
| `trade_context` | TRADE | Required | `OWN_ACCOUNT` \| `DEMO` \| `PAPER` \| `HYPOTHETICAL` — self-declared; `OWN_ACCOUNT` means an account the member independently holds; Lab stores nothing about it |
| `direction` | TRADE, PLAN | Optional | `LONG` \| `SHORT` \| `NO_TRADE` |
| `setup_context` | TRADE, PLAN | Optional | Setup and market context |
| `thesis` | TRADE, PLAN | Required for TRADE | Why |
| `planned_entry`, `planned_stop`, `planned_target` | TRADE, PLAN | Optional | Price levels as decimals |
| `planned_risk_pct` / `planned_risk_r` | TRADE, PLAN | Optional | Risk as % of the member's own risk capital and/or in R; **no currency amounts** |
| `execution_notes` | TRADE | Optional | What actually happened in execution vs plan |
| `outcome` | TRADE | Optional | `WIN` \| `LOSS` \| `BREAKEVEN` \| `OPEN` \| `NOT_TAKEN` |
| `result_r` | TRADE | Optional | Realised result in R-multiples |
| `followed_plan` | TRADE | Optional | `YES` \| `PARTIALLY` \| `NO` |
| `post_trade_review` | TRADE | Optional | Reflection |
| `lessons_learned` | all | Optional | |
| `process_observations` | all | Optional | Emotions, rule violations, behaviour |
| `body` | REVIEW, NOTE | Required | Free text |
| `tags` | all | Optional | Member's own labels |
| `visibility` | all | Required | §18.4; default `PRIVATE` |

- **No currency P&L, balance, position-size-in-money, or account identifier
  fields in V1.** Results are expressed in R and qualitative outcome, keeping
  the journal a process record, not a P&L platform. **[assumption; P3; LOQ-12]**
- Screenshots/attachments depend on the storage decision (LOQ-16); V1 core is
  text and numbers.
- Journal analytics (win rate, expectancy, average R, rule-violation patterns)
  are **Process Analytics — future** (§25). V1 may show only simple counts to
  the member (e.g. entries this month). **[v2 §20 L6, §24]**

### 18.4 Privacy and visibility

| Visibility | Member (owner) | Assigned instructors | Admin | Other members |
|---|---|---|---|---|
| `PRIVATE` (default) | ✔ | ✘ | ✘ (content) | ✘ |
| `SHARED` (with my instructors) | ✔ | ✔ | ✘ (content) | ✘ |

- Sharing is **per entry**, chosen by the member. A member may unshare an entry
  later; feedback already given remains in the record but the entry content is
  no longer visible to instructors. **[assumption]**
- Referencing an entry in an assignment submission or a milestone review
  request shares it with the reviewers of that item (after explicit
  confirmation). **[assumption]**
- **Admins have no product access to journal entry content**, private or
  shared. Operational support may see metadata only (entry count, dates,
  types) for journal-consistency tracking. Any exceptional access (legal
  request, safety concern, member-requested support) is an out-of-band,
  audited process defined outside V1 (LOQ-12). **[assumption]**
- Whether assigned instructors can see metadata (counts/dates) of *private*
  entries is LOQ-12 (recommended: yes, counts and dates only — journaling
  consistency is a development signal; content stays private).
- Journal entries are never used in marketing, public content, testimonials or
  cohort comparisons.

### 18.5 Editing and deletion

- The member may edit their own entries at any time. Instructor feedback
  records the entry's `updated_at` at the time of review; if the entry changes
  afterwards the UI shows "edited after feedback". **[assumption]**
- Member deletion of their own entries is permitted. Default: **soft delete**
  (hidden from everyone, including instructors; retained only per the platform
  retention policy). Whether the member can permanently erase is LOQ-12. **[assumption; open]**

---

## 19. Calendar

### 19.1 Definition

The **Lab calendar** shows time-bound Lab activity to members, instructors and
admins. It is Lab-owned and is **not** the Academy event domain: no shared
event table, no Academy registration, no Academy attendance. **[task brief; Academy §21]**

### 19.2 Calendar items

| Attribute | Rule | Tag |
|---|---|---|
| `item_type` | `GROUP_SESSION` \| `WORKSHOP` \| `REVIEW_SESSION` \| `COHORT_EVENT` \| `MENTOR_MEETING` \| `OTHER` | [assumption] |
| `title`, `description` | Required title | [assumption] |
| `audience` | `ALL_MEMBERS` \| `COHORT` (one cohort) \| `MEMBER` (one member) | [assumption] |
| `starts_at`, `ends_at`, `timezone` | UTC instants, `ends_at > starts_at`, IANA display timezone | [repo pattern] |
| `hosts` | Zero or more user ids (instructors/staff) | [assumption] |
| `delivery` | `ONLINE` \| `PHYSICAL` \| `HYBRID`; join URL/venue text | [assumption] |
| `join_url` | Visible only to the item's audience and hosts/admins | [assumption] |
| `recording_url` | Optional external link after the item, same visibility | [assumption] |
| `status` | `SCHEDULED` → `COMPLETED` \| `CANCELLED` (reason required); reschedule in place while `SCHEDULED` | [assumption, mirrors Academy §8] |

- **Assignment due dates are not calendar items.** The calendar view *derives*
  deadlines from assignments visible to the member, so there is one source of
  truth. **[assumption]**
- `MEMBER`-audience items (1:1 reviews, mentor meetings) are visible only to
  that member, the hosts and admins.
- Lab session attendance is **not recorded in V1** (LOQ-19). No registration
  step: the audience defines who is invited.
- Notifications/calendar invites depend on the platform notification task
  (shared with Academy OQ-5).
- A future unified "my WOLVSTREET calendar" may aggregate Academy and Lab items
  in the presentation layer; the domains stay separate. **[assumption]**

---

## 20. Cohorts

### 20.1 Definition

A **Lab cohort** is an operational grouping of Lab members for structured
development — shared pacing, sessions, group exercises and instructors — while
each member keeps an individual development path. **[v2 §17]**

### 20.2 Cohort

| Attribute | Rule | Tag |
|---|---|---|
| `name` | e.g. "Lab Cohort 08"; unique | [v2 §17] |
| `status` | `PLANNED` → `ACTIVE` → `CLOSED`; `PLANNED` → `CANCELLED` | [assumption] |
| `starts_on`, `ends_on` | Optional dates; `ends_on >= starts_on` | [assumption] |
| `capacity` | Optional; v2's "25–50" is guidance, not a constraint | [v2 §17; assumption] |
| instructors | Via instructor assignments with cohort scope (§21) | [assumption] |

The legacy Academy `Cohort` table is **not** reused for Lab (§29). **[Academy §23]**

### 20.3 Cohort membership

- A record (member, cohort, `joined_at`, `left_at`, `left_reason`:
  `MOVED` \| `REMOVED` \| `MEMBERSHIP_ENDED` \| `COHORT_CLOSED`). **[assumption]**
- A member has **at most one open cohort membership** at a time. History is
  retained. **[assumption]**
- Only admins place, move or remove members. Placement requires the member to
  be `PENDING` or `ACTIVE`. **[assumption]**
- Cohort membership is **optional** and never a prerequisite for Lab
  membership. **[task brief]** Members without a cohort use `ALL_MEMBERS`
  content and a directly assigned mentor.
- When a member becomes `ENDED`, any open cohort membership closes
  (`MEMBERSHIP_ENDED`) in the same transaction. `LAPSED` and `SUSPENDED` keep it. **[assumption]**
- When a cohort is `CLOSED`, its open memberships close (`COHORT_CLOSED`).
  Capacity counts open memberships only.
- Members see their cohort's name, dates, calendar items and instructors.
  Whether they see other members' names is LOQ-21 (recommended: not in V1).

---

## 21. Instructors and Feedback

### 21.1 Who is an instructor

A **Lab instructor/mentor** is an identity that:

1. currently holds the platform role **`MENTOR`** **[repo]**, and
2. has an open **instructor assignment** in the Lab domain:
   - scope `COHORT` (all current members of that cohort), or
   - scope `MEMBER` (one member directly).

Instructor assignment attributes: instructor `user_id`, scope, target id,
`started_at`, `ended_at`, `assigned_by`. Created and ended only by admins. **[assumption]**

An instructor is **assigned to a member** when they hold `MENTOR` and have an
open `MEMBER` assignment for that member, or an open `COHORT` assignment for the
member's current cohort. Revoking `MENTOR` or ending the assignment removes
access immediately (roles are re-read per request). **[repo]**

`ADMIN` does **not** imply `MENTOR` (roles are non-hierarchical). An admin who
also reviews members must hold both roles and an assignment. **[repo]**

### 21.2 Instructor feedback

An **instructor feedback** entry is a written review by an assigned instructor
about one subject:

| Subject | Purpose | Outcome field |
|---|---|---|
| `ASSIGNMENT_SUBMISSION` | Review of one submitted attempt | `ACCEPTED` \| `REVISION_REQUESTED` (required) |
| `PRACTICE_ATTEMPT` | Optional comment on practice | — |
| `JOURNAL_ENTRY` | Review of a **shared** entry | — |
| `DIAGNOSTIC_ATTEMPT` | Baseline review (§11.4) | baseline levels recorded as assessments |
| `MILESTONE` | Review of a milestone request | `DEMONSTRATED` \| `NOT_YET` |
| `DEVELOPMENT_PROFILE` | Periodic development review / observation | optional assessments, focus, objectives |

Rules:

- Only an assigned instructor may author feedback about a member. **[assumption]**
- **Visible to the member it concerns**, to assigned instructors and to admins.
  V1 has **no hidden instructor-only notes** about members (transparency; LOQ-22). **[assumption]**
- **History-preserving.** Feedback is append-only in effect: the author may
  correct the text, and every correction keeps the previous text as a revision
  shown as "edited". The **outcome** of a review cannot be edited; changing an
  outcome requires a new review. **[assumption]**
- **Retraction** (author or admin, reason required) hides the feedback from the
  member and keeps it in the record; retracting a review that carried an
  outcome also retracts its effect only through an explicit follow-up action
  (e.g. a new review), never silently. **[assumption]**
- Feedback authored by an instructor whose assignment later ends stays
  attributed to them and visible to the member.
- Feedback concerns process and reasoning. It must not contain trade
  instructions for live markets (editorial rule, not system-enforced). **[v2 §41.1]**

---

## 22. Member Experience

### 22.1 The dashboard

The dashboard must answer five questions immediately **[v2 §15]**. It is a
professional workspace, not a school portal. **[v2 §15, §49]**

| Question | Answered by (all derived from V1 records) |
|---|---|
| **Where am I?** | Membership state and renewal/period end; current cohort (if any); baseline status; current level per capability area |
| **What should I do today?** | A short, prioritised list: revision requests; assignments due soon/overdue; calendar items today; the next recommended lesson in the current module; unread feedback; a neutral journal prompt if no entry recently |
| **What am I working on?** | Current focus areas, current milestone, open objectives, current module |
| **How am I developing?** | Recent assessments and level changes, milestones demonstrated, latest review summary |
| **What comes next?** | Next recommended milestone, next module, next scheduled review/session |

Deliberately excluded: streaks, points, percentages as rankings, peer
comparisons, P&L figures, win rates, countdown/scarcity or upsell elements. The
"today" list is capped (recommended ≤ 5 items) to avoid clutter. **[P2, P7]**

### 22.2 Screens

| v2 screen **[v2 §16]** | V1 |
|---|---|
| Dashboard | Yes |
| Curriculum | Yes |
| Lesson | Yes (incl. attached practice) |
| Practice | Yes (text/number practice) |
| Journal | Yes |
| Calendar | Yes |
| Development (profile) | Yes |
| Profile / account | Yes — Lab onboarding answers and timezone; identity fields read-only from `UserAccount`; membership status and agreement |
| Assignments | Yes (surfaced within curriculum and dashboard; list view) |
| Market Workspace | **Future** (V2+) |
| Simulation | **Future** (V3+) |

### 22.3 Instructor experience (V1)

A list of assigned members (via cohort or direct assignment) with, per member:
submissions awaiting review, milestone review requests, shared journal entries,
diagnostic awaiting review, last review date, profile. Actions: review,
assess, set focus/objectives, record milestone outcome, create
`COHORT`/`MEMBER` assignments and calendar items within their assignments.
Delivered inside the existing authenticated application; route shape is a
design-task decision. **[assumption]**

### 22.4 Admin experience (V1)

Inside the existing admin console (`get_current_admin`) **[repo]**: members
(admit, status actions, suspend/reinstate, terminate, reactivate, entitlement
view, grants per LOQ-3), agreement versions, curriculum/module/lesson/practice
authoring, diagnostic form versions, milestone definitions, assignments,
calendar items, cohorts and cohort placement, instructor assignments, feedback
moderation (retraction), and basic operational reporting (active/lapsed/ended
counts, cohort sizes, review backlog, submissions awaiting review, time since
last review). No revenue-by-member, P&L or performance leaderboards. **[v2 §55]**

---

## 23. Authorisation and Ownership

Follows the committed layering **authentication → platform role → domain
participation → resource rules** ([authorization-boundaries.md](authorization-boundaries.md)). **[repo]**

### 23.1 Resolution of ownership

- The caller's Lab member record is resolved by `lab_member.user_id ==
  current_user.id`. **Never by email matching.** **[repo]**
- Member-facing endpoints should be "me"-shaped (no member id in the path).
  Where a record id is supplied, a record not owned by the caller returns
  **404**, not 403, so existence is not disclosed. **[repo pattern]**
- Cross-participant isolation: a member can never read another member's
  records of any kind in V1.

### 23.2 Access matrix

| Capability | Who | Checks | Failure |
|---|---|---|---|
| Any Lab function | anyone | `get_current_user` (ACTIVE `UserAccount`) | 401 |
| Membership status page, agreement acceptance | Lab member (any status) | resolve caller's Lab member record | 403 if no record |
| Onboarding | Lab member `PENDING`/`ACTIVE` | + status | 403/409 |
| Curriculum, practice, assignments, submissions, journal write, calendar, diagnostic | Lab member `ACTIVE` | + status **and** current entitlement period | 403 (stable reason code, e.g. `lab_membership_not_active`) |
| Read own records (journal, profile, feedback, submissions) when `LAPSED`/`ENDED` | Lab member | + status | per LOQ-6 |
| Review/assess/feedback/milestone outcome for member X | `MENTOR` + assigned to X | `require_role(MENTOR)` + Lab assignment check | 403; 404 for unassigned members' records |
| Read X's shared journal entries | assigned instructor | + entry `SHARED` | 404 for private |
| All operations/content/membership administration | `ADMIN` | `get_current_admin` | 401/403 |
| Read X's private or shared journal **content** | nobody via product | — | 404 |
| Staff operations | `STAFF` | not in V1 (LOQ-20) | — |

### 23.3 Implementation notes (future, not built here)

- The Lab domain will need its own access module (the pattern already named in
  the repo: e.g. `app/core/lab_access.py`) providing "resolve caller's Lab
  member", "require active Lab member" and "require assigned instructor for
  member X". This is a **Lab-specific domain helper**, built in the Lab
  implementation task. **[repo: authorization-boundaries.md "Other domains"]**
- **No** `require_product_membership()`, no `ProductMembership`, no new platform
  role, no permission tables, no policy engine / ABAC in V1. **[repo; task brief]**
- The existing `test_identity_layer_does_not_reference_product_participation`
  and authorization-boundary import tests must keep passing: identity code
  never imports Lab. **[repo]**

### 23.4 Disabled accounts

| Case | Behaviour |
|---|---|
| Member's `UserAccount` DISABLED | Cannot authenticate (401) → no Lab access. Lab member record, entitlements, journal and history are **unchanged**; the Lab status is not auto-changed. Whether billing/entitlement should be paused or ended is LOQ-23. **[repo; open]** |
| Instructor's `UserAccount` DISABLED | Cannot authenticate. Assignments remain open until an admin ends them (admin UI should flag disabled instructors). Authored feedback stays attributed. **[assumption]** |
| Account re-enabled | Access resumes according to the Lab status and entitlement at that time. **[repo]** |
| Role revoked (`MENTOR`) | Instructor access stops immediately even with an open assignment. **[repo]** |

---

## 24. Lab ↔ Academy Boundary

| Rule | Detail |
|---|---|
| Academy is optional | Nobody needs Academy to join or use Lab. **[v2 §28, §39]** |
| Lab is independently accessible | A person with no Academy history can be admitted, activated and fully use Lab. |
| No Academy → Lab entitlement | Academy registration, attendance, completion or legacy enrollment never creates, changes, discounts or gates Lab membership. **[Academy BR-35]** |
| No Lab → Academy entitlement | Lab membership creates no Academy participant record and changes no Academy state. |
| No Academy enrollment requirement | The legacy "active Academy enrollment or Academy graduate" rule is **removed** from Lab's future admission and billing paths. |
| No dependency on legacy `Enrollment` | The v2 Lab member record is keyed by `user_id`, not by `Student`/`Enrollment`. |
| No Academy table queries | No Lab service may query Academy tables (`student`, `enrollment` for Academy products, `academyenrollmentterm`, v2 Academy tables) to decide membership, access, pricing or anything else. |
| Content overlap is allowed | Lab lessons may link to public Academy resources as optional learning material; that is a content link, not a data dependency. |

### 24.1 Existing legacy coupling (documented — not changed by this task)

`app/services/lab_eligibility.py` (`evaluate_lab_eligibility`) derives Lab
eligibility **only from Academy `Enrollment` rows and `AcademyEnrollmentTerm`**.
It is called by:

- `GET /students/{student_id}/lab-eligibility` (`api/routes/students.py`);
- Lab enrollment creation (`api/routes/enrollments.py`, with a `Student` row lock);
- `create_initial_order`, `create_renewal_order` and
  `_advance_membership_for_paid_order` in `services/lab_membership.py` — so today
  an Academy status change can **block Lab billing and even block activation
  after a verified payment** (the payment is recorded with a reconciliation
  reason instead).

Required direction (amended in Task 09 under Clean-Slate D6):

1. **Retire** the legacy Lab implementation and every coupling site (Legacy
   Retirement Inventory §6.2) in the clean-slate implementation. This covers
   `lab_eligibility.py`, the `lab-eligibility` route, the Lab enrollment branch,
   and the eligibility calls in billing/settlement and in the Academy lifecycle
   projection. Nothing is frozen, refactored or kept for compatibility.
2. Build the V2 Lab member record keyed by `user_id` and a Lab-owned admission
   policy with **no Academy input**, fresh from this specification.
3. A V2 paid order depends only on Lab membership state and agreement acceptance.
4. Retire `test_lab_foundation.py` with the behaviour it pins. The V2 Lab adds
   tests that pin **independence** (e.g. "an identity with no Academy records can
   become an active Lab member"; "Academy completion does not create or change
   Lab membership").
5. No legacy Academy data is kept intact for the Lab. The legacy Academy and the
   legacy Lab retire together (Clean-Slate D5, D6).

---

## 25. Long-Term Practice Evolution

| Stage | What it is | Phase | v2 source |
|---|---|---|---|
| Concept Practice | Calculations, knowledge checks, text decision prompts, plan/risk/review exercises | **V1** | §20 L1 |
| Chart Exercises | Historical chart, future hidden; member analyses | **Future V2** | §20 L2, §25 V2 |
| Historical Scenarios | Progressive reveal of a historical market state | **Future V2** | §21, §25 V2 |
| Decision Exercises | Long / Short / Wait on a chart with rationale | **Future V2** | §20 L3, §25 V2 |
| Trade Simulation | Entry, stop, target, size, thesis against a simulated market | **Future V3+** | §20 L4, §25 V3 |
| Paper Trading | Live data, virtual account, simulated orders, virtual P&L | **Future V3+** | §20 L5, §22, §25 V4 |
| Process Analytics | Behaviour over time: risk consistency, R, rule violations, post-loss behaviour | **Future V3+** | §20 L6, §24 |
| Intelligent Development | Adaptive exercises/curriculum, AI-assisted review, recommendations | **Future V3+** | §25 V5 |

"V3+" covers v2's Lab V3–V5. v2 V2 also lists "structured trade planning": V1
covers *text-based* plan exercises; chart-anchored structured planning is V2.

**Schema guard for V1** **[P10; v2 §44]** — V1 must not create: instrument
master or market-data tables, price/candle storage, virtual accounts, orders,
fills, positions, simulated P&L, broker connections, or scoring/analytics
engines. Extension happens later by **adding** practice kinds, a separate
simulation domain, and analytics that read the journal — not by pre-building
columns now. The only forward-compatible choices V1 makes are: journal results
in R (usable by future analytics), `trade_context` as an extendable enum, and
practice `kind` as an extendable classification.

---

## 26. Domain Concepts

Names are conceptual; final table/enum names are a design-task decision and
must not collide with legacy names (`cohort`, `subscription`,
`membershipperiod`, `attendance`, `enrollment`) (§33 D4).

| Concept | Purpose | Owner / key | Lifecycle | Relationships | Phase |
|---|---|---|---|---|---|
| **LabMember** | "This identity is a Lab member"; anchor for all Lab data | Lab; unique `user_id` | §9.3 | 1:1 UserAccount; 1:N everything below | V1 |
| **Membership event log** | Append-only transitions | Lab | append-only | N:1 LabMember | V1 |
| **Entitlement period** | Time-bounded right to Lab | Lab (commercial sub-domain) | immutable | N:1 LabMember; optional 1:1 billing order | V1 |
| **Lab billing order / payment** | Commercial obligation and settlement | Lab commercial sub-domain | built fresh (legacy retired) | → entitlement period | V1 (redesign task) |
| **Agreement acceptance** | Versioned agreement/risk acknowledgement | Lab (+ consent infrastructure) | per version | N:1 LabMember | V1 (mechanism LOQ-2) |
| **Onboarding** | Starting context | Lab; 1 per member | §10.2 | 1:1 LabMember | V1 |
| **Diagnostic form (version)** | Baseline instrument content | Lab content | draft/published/retired; immutable once used | 1:N items | V1 |
| **Diagnostic attempt** | Member's baseline submission | Lab; member | §11.3 | N:1 member, N:1 form version; → assessments | V1 |
| **Development profile** | Current focus, baseline flag | Lab; 1 per member | lives with member | 1:1 LabMember | V1 |
| **Capability assessment** | Level per area with rationale | Lab; append-only | retractable | N:1 member; optional evidence refs | V1 |
| **Development objective** | Concrete objective | Lab | OPEN/ACHIEVED/DROPPED | N:1 member | V1 |
| **Curriculum / Module / Lesson** | Structured development content | Lab content | DRAFT/PUBLISHED/ARCHIVED | tree | V1 |
| **Lesson progress** | Consumption status | Lab; (member, lesson) | IN_PROGRESS/COMPLETED | N:1 member, lesson | V1 |
| **Practice exercise** | Formative exercise | Lab content | DRAFT/PUBLISHED/ARCHIVED | N:1 lesson or module | V1 |
| **Practice attempt** | One submitted try | Lab; member | immutable | N:1 exercise, member | V1 |
| **Assignment** | Structured applied work | Lab | DRAFT/PUBLISHED/ARCHIVED | optional module; audience | V1 |
| **Assignment submission** | Numbered attempts | Lab; (assignment, member) | §15.3 | → feedback (review) | V1 |
| **Journal entry** | Member's structured record | Lab; member | editable; soft delete | → feedback when shared | V1 |
| **Calendar item** | Time-bound Lab activity | Lab | SCHEDULED/COMPLETED/CANCELLED | audience: all/cohort/member | V1 |
| **Lab cohort** | Operational grouping | Lab | §20.2 | 1:N cohort memberships | V1 |
| **Cohort membership** | Member-in-cohort history | Lab | open/closed | N:1 cohort, member | V1 |
| **Instructor assignment** | Mentor ↔ cohort/member scope | Lab | open/ended | N:1 UserAccount (MENTOR) | V1 |
| **Instructor feedback** (+ revisions) | Review on a subject | Lab | editable with history; retractable | N:1 subject, member, author | V1 |
| **Milestone definition** | Checkpoint catalogue | Lab content | DRAFT/PUBLISHED/ARCHIVED | 1:N member milestones | V1 |
| **Member milestone** | Member's checkpoint status | Lab | §17.3 | evidence refs | V1 |
| Lab audit trail | Admin/instructor state changes | Lab | append-only | — | V1 (shape: design task) |
| Session attendance | Who attended Lab sessions | — | — | — | Future (LOQ-19) |
| Community spaces | Structured discussion **[v2 §18]** | — | — | — | Future |
| Membership tiers | Differentiated offerings | — | — | — | Future (LOQ-15) |
| Market workspace, simulation, practice account | **[v2 §19–22]** | separate future domains | — | — | Future V2/V3+ |
| Process analytics / review engine | **[v2 §24]** | future | — | — | Future V3+ |

Deliberately **not** introduced: a generic `ProductMembership`; a generic
"progress" table; a generic "content item" table spanning lessons, exercises and
assignments; an assessment/scoring engine; a notifications domain; a Lab-specific
platform role.

---

## 27. Lifecycle Summary

| Entity | States | Terminal |
|---|---|---|
| Lab member | `PENDING`, `ACTIVE`, `LAPSED`, `SUSPENDED`, `ENDED` (+ flag `cancel_at_period_end`) | none (`ENDED` can reactivate) |
| Entitlement period | immutable | n/a |
| Onboarding | `NOT_STARTED`, `IN_PROGRESS`, `COMPLETED` | none (editable) |
| Diagnostic form version | `DRAFT`, `PUBLISHED`, `RETIRED` | `RETIRED` |
| Diagnostic attempt | `IN_PROGRESS`, `SUBMITTED`, `REVIEWED` (+ `VOIDED` by admin before review) | `REVIEWED`, `VOIDED` |
| Content (curriculum, module, lesson, exercise, assignment, milestone definition) | `DRAFT`, `PUBLISHED`, `ARCHIVED` | none |
| Lesson progress | `IN_PROGRESS`, `COMPLETED` | none |
| Assignment submission attempt | `DRAFT`, `SUBMITTED`, `ACCEPTED`, `REVISION_REQUESTED` | `ACCEPTED` |
| Member milestone | `IN_PROGRESS`, `REVIEW_REQUESTED`, `DEMONSTRATED`, `REVOKED` | `REVOKED` |
| Development objective | `OPEN`, `ACHIEVED`, `DROPPED` | none |
| Calendar item | `SCHEDULED`, `COMPLETED`, `CANCELLED` | `COMPLETED`, `CANCELLED` |
| Lab cohort | `PLANNED`, `ACTIVE`, `CLOSED`, `CANCELLED` | `CLOSED`, `CANCELLED` |
| Cohort membership / instructor assignment | open, closed | closed |
| Instructor feedback | active, retracted (with revisions) | retracted |

All transitions are service operations (never a generic PATCH of `status`),
derive actor and time server-side, and are audited. **[repo pattern]**

---

## 28. Business Rules

Numbered for reference by the design task and future tests.

### Identity and authorisation

- **LB-1** Lab identity comes only from `UserAccount`; Lab stores no password, email identity or roles. **[repo]**
- **LB-2** Identity ≠ Lab membership ≠ authorisation: no platform role implies Lab membership, and Lab membership grants no platform role. **[repo]**
- **LB-3** Ownership of Lab member data is decided by `lab_member.user_id == current_user.id`, never by email. Records not owned (and not accessible via instructor assignment) return 404. **[repo]**
- **LB-4** A member can never read another member's Lab records. **[assumption]**
- **LB-5** No new platform role, no `ProductMembership`, no `require_product_membership()`, no permission tables or policy engine are introduced for Lab V1. **[repo]**
- **LB-6** Disabled accounts cannot use any authenticated Lab function (401); their Lab records and status are not modified by disabling. **[repo]**
- **LB-7** Instructor authority over member X requires the `MENTOR` role **and** an open instructor assignment covering X (direct, or X's current cohort). `ADMIN` alone does not confer it. **[repo; assumption]**

### Membership

- **LB-8** At most one Lab member record per `UserAccount` (unique `user_id`); it is never deleted. **[assumption]**
- **LB-9** A Lab member record is created only by an explicit admission action (admin in V1; self-service per LOQ-8), never by account creation, role grant, lead submission, Academy activity, or Floor/Mind activity. **[assumption]**
- **LB-10** Member-facing development features require status `ACTIVE` **and** a current entitlement period (`starts_at <= now < ends_at`); status alone never grants access. **[repo pattern]**
- **LB-11** `PENDING → ACTIVE` requires acceptance of the current agreement version and the start of an entitlement period. **[repo; assumption]**
- **LB-12** Entitlement periods are immutable, half-open, non-overlapping per member, and never back-fill an unpaid gap; at most one future period exists. **[repo]**
- **LB-13** Scheduled cancellation keeps access until the current period ends, cancels unpaid pending renewals, creates no refund, and can be undone while the period runs. **[repo]**
- **LB-14** Termination is admin-only, immediate, requires a reason, and does not delete entitlement periods. **[assumption]**
- **LB-15** Reactivation reuses the same member record; all prior records remain. **[assumption]**
- **LB-16** Time-driven membership transitions are applied only by an idempotent, dry-run-first reconciliation; each transition is logged with actor/system, time, from, to and reason. **[repo pattern]**
- **LB-17** No domain rule or schema constraint depends on the literal Lab price; billing orders snapshot the configured price at creation. **[assumption]**
- **LB-18** A `SUSPENDED` member has no development-feature access regardless of entitlement. **[assumption]**

### Academy and cross-product independence

- **LB-19** Lab admission, activation, billing, settlement and access never read Academy tables or legacy Academy enrollment state. **[v2 §28; task brief]**
- **LB-20** Lab never creates or modifies Academy participant records, registrations, attendance, `Student` or Academy `Enrollment`. **[task brief]**
- **LB-21** Academy participation/completion never creates or changes a Lab member record, entitlement, agreement or price. **[Academy BR-35]**
- **LB-22** Joining Lab creates no Floor, Mind, Intelligence or Desk relationship; no Lab record (milestone, profile, tenure) is an eligibility input to another product unless a future recorded decision says so. **[v2 §28; task brief]**

### Onboarding and diagnostic

- **LB-23** Onboarding requires exactly the V1-required fields of §10.3 and collects none of the §10.4 data. **[assumption]**
- **LB-24** The diagnostic can be started only after onboarding is `COMPLETED`. **[assumption]**
- **LB-25** One baseline diagnostic attempt per member in V1 (an admin-voided unreviewed attempt does not count), unless LOQ-9 introduces admin-issued re-baselining. **[assumption]**
- **LB-26** A diagnostic form version with any attempt is immutable. **[assumption]**
- **LB-27** The diagnostic produces no composite score; knowledge items are auto-marked per item only. **[v2 §13]**
- **LB-28** Only an assigned instructor reviews a diagnostic; the review records a level and rationale for every capability area and sets the profile baseline. **[assumption]**

### Development profile

- **LB-29** Capability assessments are append-only; "current level" is the latest non-retracted assessment per area; retraction requires a reason. **[assumption]**
- **LB-30** Only assigned instructors create assessments; members cannot set their own levels. **[assumption]**
- **LB-31** The development profile contains no currency amounts, balances, P&L, win rate, account identifiers or credentials. **[P3]**

### Curriculum and progress

- **LB-32** Members see only `PUBLISHED` content whose parents are `PUBLISHED`. **[assumption]**
- **LB-33** Published content is archived, never deleted; archiving never deletes progress, attempts or submissions. **[P8]**
- **LB-34** V1 does not lock lessons behind prerequisites. **[assumption; LOQ-10]**
- **LB-35** Lesson completion is self-declared and never changes a capability level or milestone by itself. **[v2 §10]**
- **LB-36** Module work status is derived (§13.5), never stored. **[assumption]**

### Practice and assignments

- **LB-37** Practice attempts are unlimited and immutable once submitted; objective items are auto-marked on submission. **[assumption]**
- **LB-38** Practice results are never aggregated into scores, ranked, or shown to other members. **[P7]**
- **LB-39** An assignment submission attempt is immutable once submitted; at most one draft per (assignment, member). **[assumption]**
- **LB-40** Only an assigned instructor can review a submission; each review carries exactly one outcome (`ACCEPTED` or `REVISION_REQUESTED`). **[assumption]**
- **LB-41** After an `ACCEPTED` attempt no further attempts are accepted for that assignment. **[assumption]**
- **LB-42** Late submission is allowed and flagged; no automatic penalty. **[assumption; LOQ-14]**

### Journal

- **LB-43** Journal entries are owned by the member; default visibility `PRIVATE`. **[assumption]**
- **LB-44** Instructors can read only entries the member has `SHARED` or explicitly referenced in an item they review. **[assumption]**
- **LB-45** No admin API exposes journal entry content. **[assumption; LOQ-12]**
- **LB-46** Journal entries contain no currency P&L, balance or account identifier fields and are never treated as a financial record, imported, or reconciled with a broker in V1. **[assumption; v2 §22]**
- **LB-47** Member deletion of an entry hides it from everyone; physical erasure follows LOQ-12. **[open]**

### Calendar and cohorts

- **LB-48** Lab calendar items are Lab-owned and never stored in or linked to Academy event/session tables. **[task brief]**
- **LB-49** Calendar items are visible only to their audience, hosts and admins; join links likewise. **[assumption]**
- **LB-50** Assignment due dates are derived into the calendar view, not duplicated as calendar items. **[assumption]**
- **LB-51** A member has at most one open cohort membership; cohort membership is never required for Lab membership. **[assumption; task brief]**
- **LB-52** Ending a membership closes its open cohort membership in the same transaction; closing a cohort closes its open memberships. **[assumption]**
- **LB-53** Lab cohorts do not use the legacy Academy `Cohort` table. **[Academy §23]**

### Feedback and milestones

- **LB-54** Feedback is visible to the member it concerns; V1 has no hidden instructor notes about members. **[assumption; LOQ-22]**
- **LB-55** Feedback text corrections preserve prior revisions; review outcomes are never edited in place. **[assumption]**
- **LB-56** A milestone is `DEMONSTRATED` only by an assigned instructor with rationale and ≥ 1 evidence reference; `REVOKED` only by an admin with a reason. **[assumption]**
- **LB-57** Milestones and assessments are never public, never compared between members, and confer no certificate, badge or eligibility. **[v2 §41.5]**

### Historical records

- **LB-58** Lab records are never hard-deleted by ordinary operations (the only member-initiated exception is journal deletion per LOQ-12). **[P8]**
- **LB-59** V2 Lab financial records (billing orders, payments, entitlement periods) are append-oriented and never rewritten by ordinary operations. Legacy Lab financial rows are development/test data and are **not** preserved or re-anchored; they retire with the legacy model (Clean-Slate D1, D6). *(Amended in Task 09.)* **[assumption]**

### Future boundaries

- **LB-60** Lab V1 creates no market-data, instrument, virtual-account, order, position, simulation or broker-integration structures. **[v2 §44, §45]**
- **LB-61** No Lab feature distributes signals, copies trades, manages accounts, holds credentials, processes payouts or promises returns. **[v2 §41]**

---

## 29. Legacy Implementation Mapping

> **Clean-slate amendment (Task 09).** This section originally re-anchored and
> preserved parts of the legacy Lab: MODIFY for its billing core, and
> MIGRATE/HISTORICAL for Lab enrollments, subscriptions and financial rows.
> Under the pre-production clean-slate decisions
> ([WOLVSTREET_PreProduction_Clean_Slate_Decisions.md](WOLVSTREET_PreProduction_Clean_Slate_Decisions.md),
> D1–D3, D6), the legacy Lab implementation is **retired completely**. There are
> no live members or payments to migrate, no legacy row is preserved, and nothing
> is re-anchored. The V2 Lab is built fresh from this specification on the fresh
> V2 migration baseline. The component-level retirement map is
> [WOLVSTREET_PreProduction_Legacy_Retirement_Inventory.md](archive/WOLVSTREET_PreProduction_Legacy_Retirement_Inventory.md) §5–§6.

Inspected on `dev` at `44c25ee`. The current Lab implementation is a **paid
monthly "funded-trader preparation / payout-readiness" membership for current
Academy students and graduates**. It is modelled as an `Enrollment` of a legacy
`Student` in a `LAB` `Product`, gated by Academy enrollment status, with signed
Lab consent PDFs and a billing core (`BillingOrder` → `Payment` →
`MembershipPeriod`, with `Subscription` as the period container). It is legacy
evidence, not the target architecture. **[v2 §42]**

Classes:

- **KEEP**: valid infrastructure.
- **REPLACE**: superseded by a V2 Lab concept; the legacy code/table is removed
  and the V2 concept is built fresh.
- **RETIRE**: removed completely.
- **FUTURE**: later phase.

Where the legacy billing core embodied good *behaviours*, those behaviours are
already specified as V2 requirements (§6, §9). They are rebuilt, not carried as
code.

### 29.1 Models and schema

| Component | Today | Class | Direction |
|---|---|---|---|
| `UserAccount`, `UserRole`, `IdentityRole` (`MENTOR` etc.) | Canonical identity and roles | **KEEP** | Lab keys on `user_id`; uses `MENTOR`/`ADMIN`; no new role |
| `Student` (as Lab anchor) | Lab enrollments hang off Academy-domain `Student` | **RETIRE** | `Student` is retired entirely (Clean-Slate D4). The Lab member record is keyed by `user_id` |
| `Enrollment` rows of `ProductType.LAB` | The Lab relationship (PENDING/ACTIVE/COMPLETED/WITHDRAWN) | **RETIRE** | Development/test data only; nothing is migrated |
| `Product` row type `LAB` + fixed-price validation | Catalog anchor enforcing ₹4,999/monthly | **RETIRE** | Price becomes Lab commercial configuration snapshotted on orders (§6) |
| `ProductType.LAB` enum value | Product type, and `Lead.interested_in` | **RETIRE** | Any future Lead gets its own interest vocabulary (Clean-Slate D7) |
| `BillingOrder` (Lab purposes), `ck_billingorder_purpose_amount` (= 4999.00) and billing triggers | Purpose-aware order keyed to `enrollment_id` | **REPLACE** | Lab-owned billing order keyed to the Lab member, with a price snapshot and no hard-coded amount; designed with LOQ-1 |
| `Payment` | Settlement record keyed to `enrollment_id` | **REPLACE** | Lab-owned settlement record; designed with LOQ-1 |
| `MembershipPeriod` | Immutable half-open paid interval keyed to `subscription_id` | **REPLACE** | Lab entitlement period keyed to the Lab member (§9.2) |
| `Subscription` (Lab usage) | Period container + `cancel_at_period_end` + reconciled status | **RETIRE** | Cancellation flag and status belong to the Lab member record (§9) |
| `LegalConsent` / `ConsentTemplateVersion` / artifacts for `LAB_MEMBERSHIP_AGREEMENT`, `LAB_RISK_ACKNOWLEDGEMENT` | Signed-PDF, admin-verified consent per enrollment | **RETIRE** | Lab agreement acceptance is designed fresh (LOQ-2). The document-security pipeline is a retirement candidate (Clean-Slate D9) |
| Consent template storage `storage/consents/templates/lab_risk_acknowledgement/` | Local published template artifact | **RETIRE** | Local dev data; the v2 agreement text is written fresh (§32 C5) |
| `EvaluationCycle`, `EvaluationAttempt`, `EvaluationRetryPayment`, `Reward` | Retired, archived, DB-frozen on PostgreSQL | **RETIRE** | Never part of Lab; no Lab concept (milestone, diagnostic) derives from or resembles them |
| Legacy `Cohort` | Academy training batch | **RETIRE** | Lab cohorts are a new Lab-owned concept |
| `Lead` (`interested_in = lab`), public `POST /leads` | Enquiry-only Lab "Apply" | Working decision (Clean-Slate D7) | A neutral CRM enquiry may remain, detached from `Student`/Enrollment/`ProductType`; it creates no member |
| `AdmissionAppointment` | Admin-scheduled counselling for leads | **RETIRE** (candidate, Clean-Slate D8) | Not a membership prerequisite; retained only if a V2 requirement asks for scheduling |
| Alembic `4a9f2c7d8e31_add_lab_product_type`, `8b6e1d4f2a90_add_lab_membership_billing` | Legacy chain | **RETIRE** | The active lineage is reset to a fresh V2 baseline (Clean-Slate D3); Git history keeps the files |

### 29.2 Services, core and scripts

| Component | Today | Class | Direction |
|---|---|---|---|
| `services/lab_eligibility.py` (`evaluate_lab_eligibility`) | Eligibility from Academy `Enrollment` + `AcademyEnrollmentTerm` | **RETIRE** | V2 Lab admission policy has no Academy input (§9.4, §24.1) |
| `schemas/lab.py` (`LabEligibilityReason`, `LabEligibilityResponse`) | Academy-based reason codes | **RETIRE** | New Lab membership reason codes (e.g. `lab_membership_not_active`) are defined with the V2 API |
| `services/lab_membership.py` | Orders, settlement, periods, cancellation, reconciliation; calls Academy eligibility | **REPLACE** | V2 Lab membership/billing services are built fresh. The behaviours in §6/§9 are requirements; the code is not reused |
| `core/lab_policy.py` (`LAB_LAUNCH_PRICE`, `LAB_BILLING_UNAVAILABLE`) | Hard-coded price; stale guard message | **RETIRE** | Price → configuration |
| `core/product_operations.py` | Product-type write-path policy | **RETIRE** | Obsolete once `Product`/`Enrollment` retire |
| `services/consent.py` `LAB_REQUIRED_CONSENT_TYPES` | Two required Lab documents per enrollment | **RETIRE** | Replaced by the LOQ-2 decision |
| `services/enrollment_guards.py`, `enrollment_activation.py` Lab branches | Enrollment-keyed Lab guards/activation | **RETIRE** | — |
| `scripts/reconcile_lab_memberships.py` | Dry-run/apply expiry reconciliation | **RETIRE** | The V2 reconciliation follows the same operator *pattern* (LB-16) and is written fresh |
| `scripts/verify_lab_postgresql.py`, `verify_lab_billing_postgresql.py` | PostgreSQL verification | **RETIRE** | — |
| `scripts/seed_academy_demo.py` `_ensure_lab_product` | Seeds ₹4,999 Lab product | **RETIRE** | V2 seeds are written with the V2 domain |
| `core/academy_access.py` | Academy participant resolution | Not used by Lab | Lab gets its own access module (§23.3) |
| `core/legacy_retirement.py`, `core/evaluation_policy.py` | 410 responses for retired evaluation/reward writes | **RETIRE** | Unneeded once the routes are removed |

### 29.3 API routes

| Route(s) | Today | Class | Direction |
|---|---|---|---|
| `GET /students/{id}/lab-eligibility` | Admin; Academy-based eligibility | **RETIRE** | — |
| `POST /enrollments` Lab branch | Creates PENDING Lab enrollment after Academy eligibility | **RETIRE** | V2 Lab member admission |
| `GET /enrollments/{id}/lab-membership` | Admin membership projection | **REPLACE** | Lab-member-keyed admin projection |
| `POST /enrollments/{id}/lab-billing-orders/initial` \| `/renewal`; `POST /lab-billing-orders/{id}/manual-settlement`, `/payment-link` | Enrollment-keyed billing | **REPLACE** | V2 Lab billing API, designed with LOQ-1 |
| `GET /lab-subscriptions/{id}/periods`, `POST …/cancel-at-period-end`, `…/undo-cancellation` | Subscription-keyed | **REPLACE** | Lab-member-keyed |
| `POST /admin/lab-memberships/reconcile` | Admin reconciliation | **REPLACE** | V2 lifecycle reconciliation |
| `GET /admin/billing-orders`; dashboard/finance Lab collection totals (`admin.py`, `finance.py`) | Legacy finance views | **RETIRE** | V2 finance reporting is designed with the V2 billing model |
| Razorpay webhook (`webhooks.py`) → `settle_billing_order` | Trusted settlement | **RETIRE** | Gateway selected after the V2 billing model (Clean-Slate D10) |
| Generic payment/subscription lockdown routes | Lockdown of generic paths | **RETIRE** | Obsolete with the legacy model |
| Member-facing Lab API | **Does not exist** | **FUTURE** (Lab V1 implementation) | §23 |

### 29.4 Tests

| Test | Pins | Class |
|---|---|---|
| `tests/test_lab_foundation.py` | Academy-based eligibility, fixed price, no-cohort Lab enrollments | **RETIRE**. The V2 Lab adds independence tests (e.g. "an identity with no Academy records can become an active Lab member"; "Academy completion does not create or change Lab membership") |
| `tests/test_lab_membership_billing.py` | Legacy consent, orders, settlement, periods, webhook, cancellation, reconciliation | **RETIRE**. V2 billing tests are written with the V2 billing model |
| `tests/test_student_identity_boundary.py` | Student link and Lab eligibility | **RETIRE**. Its identity-layer source-scan test moves to a retained file |
| `tests/test_authorization_boundaries.py` | Boundaries | **KEEP** the role/authentication/import-boundary guarantees; retire the `Student` participant tests (Clean-Slate D11) |
| `tests/test_subscriptions.py`, legacy parts of `tests/test_postgres_migrations.py` | Lockdown, snapshot, legacy smoke routes | **RETIRE** / rewrite for the V2 baseline |
| `frontend/tests/labContent.test.mjs`, `labAdminCompatibility.test.mjs` | Current Lab copy/admin compatibility | **RETIRE** (replaced when V2 Lab UI and copy exist) |

Legacy tests are removed together with the behaviour they pin, and count-based
route assertions are replaced by behavioural guarantees (Clean-Slate D11).

### 29.5 Frontend and docs

| Component | Today | Class |
|---|---|---|
| `frontend/src/pages/public/Lab.jsx`, `labContent.js` | "Funded Trader Preparation", evaluation-rule mapping, payout readiness, Academy-only eligibility, ₹4,999 hard-coded | **REPLACE** (frontend task, with legal/compliance review) |
| `frontend/src/api/labMemberships.js`, Lab sections of `components/Students/StudentEnrollmentWorkspace.jsx` | Admin Lab billing inside the Academy student workspace | **RETIRE**; V2 Lab member admin screens are built fresh |
| Member-facing Lab UI | Does not exist | **FUTURE** |
| `docs/wolvs-lab-foundation.md`, `docs/wolvs-lab-membership-lifecycle.md`, `docs/wolvs-lab-frontend-handoff.md` | Academy-gated, payout-readiness Lab | **RETIRE** (Git history retains them) |
| `docs/product-write-path-policy.md` | Legacy product write paths | **RETIRE** |

---

## 30. V1 Scope, Later, Out of Scope

| V1 — build now | Later — future phases | Out of scope — Lab is not this |
|---|---|---|
| Lab member record keyed by `user_id`; lifecycle PENDING/ACTIVE/LAPSED/SUSPENDED/ENDED; reactivation | Membership pause (LOQ-7) | Brokerage integration |
| Entitlement periods; Lab-owned billing built fresh (orders, settlement, manual + gateway link, cancellation at period end, reconciliation) | Automatic recurring charges, trials, coupons, proration, tax/GST invoicing (LOQ-1) | Exchange execution |
| Versioned agreement / risk acknowledgement | Membership tiers (LOQ-15) | Live order routing |
| Onboarding (minimal required fields) | Self-serve join-and-pay (LOQ-8) | Funded-account management / evaluations |
| Baseline diagnostic with instructor review | Repeat diagnostics (LOQ-9) | Payout processing / rewards / profit share |
| Development profile: assessments, focus, objectives, reviews, timeline | Automatically generated development plans (V3+) | Signal distribution |
| One curriculum: modules, lessons, lesson progress | Curriculum versioning/tracks (LOQ-13); gating (LOQ-10) | Copy trading |
| Text/number practice exercises and attempts | Chart exercises, historical scenarios, decision exercises (V2) | Guaranteed returns or income claims |
| Assignments and reviewed submissions | Trade simulation, paper trading, practice account (V3+) | Direct financial-account management / credential custody |
| Journal (plan/trade/review/note), private by default, per-entry sharing | Journal attachments (LOQ-16); trade-history import (post-V3) | Live market simulation infrastructure (in V1) |
| Lab calendar (sessions, reviews, cohort events, mentor meetings) | Session attendance (LOQ-19); notifications | Complex AI coaching |
| Lab cohorts and cohort membership history | Community spaces (v2 §18) | Gamification (XP, badges, streaks) |
| Instructor assignments; instructor feedback with revision history | Staff role operations (LOQ-20); instructor-private notes (LOQ-22) | Public leaderboards / performance rankings |
| Milestone definitions and member milestones | Process analytics on the journal (V3+) | Investment advice / portfolio management |
| Member dashboard answering the five questions | Market workspace (V2+) | P&L showcase / lifestyle marketing |
| Admin and instructor operations; basic operational reporting | Intelligent development (V3+) | Academy participation management (Academy's domain) |
| Tests pinning §28 rules, including Academy independence | Unified cross-product calendar (presentation only) | A generic LMS or `ProductMembership` platform |

---

## 31. Open Questions

This section separates three kinds of statement, which carry different weight:

| Kind | Meaning | Can later implementation rely on it? |
|---|---|---|
| **Architecture decisions** (§31.1) | Constraints intentionally locked by v2 or committed Phase 2 work. | Yes — they are requirements. Changing one needs an explicit architecture decision. |
| **Product assumptions** (§31.2, tagged **[assumption]**) | Current working directions chosen by this spec so the domain can be designed. | As working direction only; product review may change them without contradicting v2. |
| **Open questions** (§31.3, tagged **[open]**) | Decisions that require a future human/product decision. | **No.** A recommended default is a suggestion to keep engineering unblocked, not a settled business rule. Implementation must not hard-code it as if decided; where it must proceed first, it should keep the choice easy to change. |

### 31.1 Architecture decisions (settled — not open)

- Lab is an independent product domain; its member record is keyed by
  `user_id`, unique per identity. **[repo]**
- No generic `ProductMembership`, no `require_product_membership()`, no new
  platform role, no policy engine. **[repo]**
- Lab does not depend on, read, or write Academy; Academy does not feed Lab. **[v2 §28; repo; Academy §20]**
- Lab never creates Floor/Mind/other product access. **[v2 §28]**
- Access is derived from membership status **and** an entitlement period. **[repo pattern]**
- V1 excludes simulation, market data, broker integration, AI coaching. **[v2 §44, §45]**
- Lab cohorts do not reuse the legacy `Cohort` table. **[Academy §23]**

### 31.2 Product assumptions made by this spec

(Current working directions, not locked; changeable in review without contradicting v2; tagged **[assumption]** inline.)

- Member lifecycle `PENDING/ACTIVE/LAPSED/SUSPENDED/ENDED`; reactivation reuses the record.
- Admin-initiated admission in V1.
- Onboarding field set and the "never collect" list.
- One instructor-reviewed baseline diagnostic; no composite score; diagnostic does not gate curriculum.
- Eight capability areas and four qualitative levels.
- Instructor-only capability assessments; append-only with retraction.
- One curriculum; no prerequisite locking; lesson completion self-declared.
- Unlimited formative practice attempts with auto-marking.
- Assignment audiences all/cohort/member; numbered immutable submission attempts; late allowed and flagged.
- Journal private by default; per-entry sharing; no admin content access; no currency P&L fields.
- Calendar audiences; deadlines derived; no attendance.
- At most one open cohort membership; cohort optional.
- Instructor = `MENTOR` role + Lab instructor assignment; no hidden notes; feedback revisions.
- Milestones demonstrated by assigned instructor with evidence; revocation admin-only.

### 31.3 Unresolved business/product decisions — `OPEN QUESTION`

Every entry below remains open until a human/product decision is recorded. The
last column is a recommended default (working direction), **not** a decision.

| ID | OPEN QUESTION | Why it matters | Recommended default (not locked) |
|---|---|---|---|
| **LOQ-1** | **Exact commercial/billing model:** final price, recurring auto-charge vs manual renewal, trials, discounts, GST/tax and invoices, refunds (incl. on termination), treatment of an already-paid future period when cancelling. | Drives the billing redesign; legal/finance. | A manual-renewal model (no auto-charge, no refunds in-system), like the retired legacy flow but built fresh on the Lab member; price as configuration; tax/invoice as a separate finance decision. |
| **LOQ-2** | **Agreement mechanism:** keep admin-verified signed PDFs, or a versioned click-through acceptance recorded on the member? Final text of the agreement and the (rewritten) risk acknowledgement. | Compliance; onboarding friction; operational load. | Versioned click-through acceptance for self-service; retain the PDF infrastructure for any document legal requires in signed form. Needs legal sign-off. |
| **LOQ-3** | Are admin **complimentary grants** (entitlement without payment — pilots, scholarships, staff) allowed in V1? | Operational flexibility vs revenue control/audit. | Allowed for ADMIN with required reason, fully audited. |
| **LOQ-4** | **Diagnostic scoring vs qualitative assessment:** are four qualitative levels right? Should knowledge-check results be shown to the member as numbers? | Avoid "IQ-like score" (v2 §13) while staying useful. | Four qualitative levels with rationale; per-item correctness only; no totals. |
| **LOQ-5** | How long may a member stay `LAPSED` before automatically becoming `ENDED`? | Operational clarity; data retention. | No automatic ending in V1; admin closes; revisit with retention policy. |
| **LOQ-6** | What can `LAPSED`/`ENDED` members access — read-only own records, export, or nothing? | Member data rights vs paid value. | Read-only access to their own journal, profile, feedback and submissions; export is FUTURE. |
| **LOQ-7** | **Membership pause** (e.g. exams, illness): supported, and does it extend the paid period? | Commercial and lifecycle complexity. | Not in V1; handle by cancelling and later reactivating. |
| **LOQ-8** | **Admission model:** open self-serve join-and-pay, application with selection/readiness screening, or admin-only? Selection criteria if any (never Academy-based). Depends on public account acquisition (shared with Academy OQ-1). | Defines the join flow and public copy. | V1 admin-admitted from enquiry; self-serve later once public signup exists. No Academy criterion under any option. |
| **LOQ-9** | Is a new diagnostic required on reactivation after a long absence, or ever periodically? | Baseline accuracy. | Not required in V1. If adopted later: an admin may issue a new baseline after a long absence; the earlier reviewed attempt is kept as history, not voided. |
| **LOQ-10** | Should curriculum progression be gated (prerequisites, baseline required first)? | Structure vs autonomy. | No gating in V1; recommended order only. |
| **LOQ-11** | **Instructor/mentor model:** mentor-to-member ratio, direct mentor for every member vs cohort instructors only, periodic review cadence, response-time expectations, whether external/part-time mentors are used. | Operating cost; product promise. **Staffing and review frequency are human product/operational decisions, not architecture.** Implementation must not assume a fixed instructor-to-member ratio, a mandatory review cadence, or that every member has an instructor, unless this decision explicitly establishes it. | *Recommended direction only (not locked):* every `ACTIVE` member has at least one assigned instructor (via cohort or direct); monthly development review. |
| **LOQ-12** | **Journal privacy and retention:** instructor visibility of private-entry metadata; physical erasure on member request; exceptional admin access process; should currency P&L ever be allowed; retention after `ENDED`. | Privacy, legal, product trust. | Metadata (counts/dates) visible to assigned instructors; soft delete in product with erasure via a documented request process; no currency P&L; retention per platform policy. |
| **LOQ-13** | Curriculum versioning and multiple tracks (e.g. futures-focused vs FX-focused). | Content evolution without breaking progress. | Single curriculum, in-place edits, archive-not-delete; versioning when a second track is needed. |
| **LOQ-14** | Consequences of missed assignment due dates. | Accountability vs pressure. | None automatic; visible to instructor. |
| **LOQ-15** | Should Lab eventually support **membership tiers** (e.g. with/without 1:1 mentoring, digital vs Financial Centre)? | Commercial model; schema. | No tiers in V1; do not model them. |
| **LOQ-16** | **File uploads** (journal screenshots, submission attachments): allowed, and via which storage/scanning pipeline? | Storage/malware/retention decisions are already open platform-wide. | Links and text only in V1; reuse the private scanned storage pipeline when approved. |
| **LOQ-17** | **Milestone semantics:** can a demonstrated milestone lapse (e.g. journaling consistency not sustained)? Is there a recommended milestone order per stage? Who authors the catalogue? | Meaning of "demonstrated". | No expiry in V1; recommended order; catalogue authored by Lab leadership, entered by admins. |
| **LOQ-18** | Should Lab ever *display* a member's Academy history (for instructor context)? | Cross-product data sharing. | No in V1; if later, explicit Academy read service + member consent, never eligibility. |
| **LOQ-19** | Should attendance at Lab sessions/reviews be recorded? | Accountability data vs admin burden. | Not in V1. |
| **LOQ-20** | Should `STAFF` (not only `ADMIN`) operate Lab (content, cohorts, membership)? | Existing role-split debt (shared with Academy OQ-16). | V1 ADMIN-only; move routes deliberately later. |
| **LOQ-21** | **Public/private profile behaviour:** do cohort peers see each other's names? Is there any member-visible profile to others? Any public profile? | Privacy vs community. | No peer lists and no public profiles in V1; cohort name, schedule and instructors only. |
| **LOQ-22** | Do instructors need private notes about members not visible to the member? | Transparency vs practical mentoring. | No in V1. |
| **LOQ-23** | When a member's `UserAccount` is DISABLED, should the Lab membership/entitlement be paused, ended, or left running? | Billing fairness; data integrity. | Left unchanged automatically; admin decides and records a reason. |
| **LOQ-24** | **Future Floor relationship:** may Floor later use Lab data (tenure, milestones) for eligibility or recommendation? | v2 §28 leaves Floor eligibility to "future rules". | Only by an explicit Floor decision with member consent; Lab exposes nothing by default. |
| **LOQ-25** | **Future Mind relationship:** may Lab surface Mind resources (e.g. after repeated loss-related journal observations)? | Sensitive; clinical boundary (v2 §37). | Neutral static link only; no data sharing; no behavioural triggers. |
| **LOQ-26** | **Future Intelligence relationship:** any Lab use of Intelligence research/data? | Product separation (v2 §31). | None planned; would be a content link, not a data dependency. |
| **LOQ-27** | **Legacy Lab cut-over:** are there live Lab enrollments/paid periods today? How are they honoured and migrated (especially rows whose `Student` has no `user_id`)? Does current Academy-gated Lab stop admitting before Lab V1 launches? | Customer commitments; migration design. | **RESOLVED (Task 09, Clean-Slate D1/D6):** WOLVSTREET is pre-production, so there are no live Lab members or paid periods. Legacy Lab rows are development/test data; nothing is honoured, migrated or frozen, and the legacy Lab is retired completely. |
| **LOQ-28** | Public Lab positioning and legal copy (replacing "funded trader preparation") — who approves and when? | Compliance (v2 §54). | Product + legal sign-off before the public page changes (frontend task). |

---

## 32. Architectural Conflicts Found

| # | Conflict | Where | Resolution in this spec |
|---|---|---|---|
| C1 | Lab eligibility, enrollment creation, order creation, renewal and **post-payment activation** all depend on Academy `Enrollment`/`AcademyEnrollmentTerm`. | `services/lab_eligibility.py`, `api/routes/enrollments.py`, `services/lab_membership.py`, `api/routes/students.py` | Contradicts v2 §28 and the identity boundary. Replaced by Lab-owned admission (§9.4, §24.1, LB-19). Not changed here. |
| C2 | Public Lab page, content and legacy docs position Lab as "Funded Trader Preparation", "payout readiness", "evaluation rule mapping", exclusive to Academy students/graduates. | `frontend/src/pages/public/Lab.jsx`, `labContent.js`, `docs/wolvs-lab-*.md` | Contradicts v2 §8–§10, §41.8. REPLACE (§29.5, LOQ-28). |
| C3 | Price hard-coded as a DB check constraint (`ck_billingorder_purpose_amount`), in `LAB_LAUNCH_PRICE`, in product/enrollment validation, seed data and frontend copy. | `models/lab_membership.py`, `core/lab_policy.py`, `api/routes/products.py`, `api/routes/enrollments.py`, `scripts/seed_academy_demo.py`, `labContent.js` | v2 §9 says ₹4,999 is not final. Price becomes configuration (§6, LB-17). |
| C4 | Lab relationship anchored on Academy-domain `Student`/`Enrollment` instead of identity. | `Enrollment`, `Subscription`, `BillingOrder`, `Payment`, `LegalConsent` | New Lab member keyed by `user_id`; legacy rows retire (§29.1, amended Task 09). |
| C5 | Lab risk document is a "Third-Party **Provider** Acknowledgement" — funded-account framing. | `ConsentDocumentType.LAB_RISK_ACKNOWLEDGEMENT`, template artifacts | Keep the requirement; rewrite the content (§9.8, LOQ-2). |
| C6 | `Subscription` is documented as "preserved legacy" but is the live container for Lab periods and cancellation. | `models/subscription.py` | Internal inconsistency; resolved by moving lifecycle to the Lab member (§29.1). |
| C7 | `LAB_BILLING_UNAVAILABLE` says Lab billing is "not configured in Batch 4A" while Lab billing exists. | `core/lab_policy.py`, `services/enrollment_guards.py` | Stale wording on a generic-finance guard; debt (§29.2). |
| C8 | v2 §9 says the fee covers "community" and "simulation", but v2 §25/§45 exclude simulation from V1 and v2's V1 list does not include community. | v2 itself | Not a contradiction of this spec; public copy for V1 must not promise simulation or community (LOQ-28). |
| C9 | v2 §23 lists journal analytics (win rate, expectancy, drawdown) while the task requires the journal not to be a P&L platform. | v2 §23 vs task brief | V1 stores results in R and qualitative outcomes only; analytics are future Process Analytics (§18.3, §25). |
| C10 | Academy spec §21.2 lists Lab-owned concepts ("membership, onboarding, diagnostics, curriculum, journal, cohorts, feedback") — consistent. Academy spec §20 says "Lab does not read Academy tables in V1" — consistent with LB-19. | — | No conflict with the Academy specification was found. |

---

## 33. Implementation Dependencies and Next Steps

### 33.1 Dependencies

| # | Dependency | Owner | Blocks |
|---|---|---|---|
| D1 | Decisions on LOQ-1, LOQ-2, LOQ-8, LOQ-11, LOQ-12 (LOQ-27 resolved by the Clean-Slate Decisions) | Product / legal / human review | Lab domain model, billing design |
| D2 | Public account acquisition (shared with Academy OQ-1) | Identity domain task | Self-serve admission only |
| D3 | Lab access module (`lab_access.py`-style): resolve member, require active member, require assigned instructor; keep Task 03/04 boundary tests green | Lab implementation task | Member and instructor APIs |
| D4 | **Naming:** legacy tables/enums `cohort`, `subscription`, `membershipperiod`, `enrollment`, `SubscriptionStatus`, `EnrollmentStatus` exist today and are removed by the reset; Lab V1 names should still be Lab-prefixed and unambiguous (e.g. `lab_member`, `lab_entitlement_period`, `lab_cohort`, `lab_cohort_membership`, `lab_journal_entry`, …) | Lab domain model task | Migrations |
| D5 | V2 Lab tables are created on the **fresh V2 migration baseline** (Clean-Slate D3), not as additive revisions on the legacy chain. Legacy tables and constraints (incl. `ck_billingorder_purpose_amount`) disappear with the reset | Migration-baseline task, then Lab implementation task | Everything |
| D6 | V2 Lab billing design: Lab-owned orders/settlement/entitlement periods keyed to the Lab member; price configuration; payment provider selected after the model (Clean-Slate D10) | Lab billing task | Paid activation |
| D7 | ~~Identity reconciliation of legacy Lab `Student` rows~~ — **not required** (Clean-Slate D4); `Student` and its reconciliation tooling retire | — | — |
| D8 | Notification capability (shared with Academy OQ-5) | Platform task | Reminders, review notices |
| D9 | Storage/scanning decision for attachments (LOQ-16) | Platform/legal | Journal/submission uploads |
| D10 | Frontend: public Lab page, member workspace, instructor views, admin Lab screens | Frontend tasks | User-visible launch |

### 33.2 Proposed next engineering steps

Each is a separate, narrowly scoped task; none is started by this spec.

1. **Human/product review of this spec**, resolving at least LOQ-1, LOQ-2, LOQ-8, LOQ-11 and LOQ-12 (LOQ-27 is resolved by the Clean-Slate Decisions).
2. **Codebase-wide gap analysis** (v2 §46 Phase 3) consolidating the Academy §23 and Lab §29 classifications.
3. **Lab V1 domain model & API design** — tables, constraints, enums (D4), services, endpoint contracts, reason codes, access module (D3), audit shape.
4. **Lab billing design** (D6): the V2 Lab-owned billing model, price configuration, provider selection, and the operating procedure. No legacy periods are migrated.
5. ~~Legacy Lab migration & freeze~~: **superseded (Task 09)**. The legacy Lab and all Academy coupling are removed by the clean-slate implementation, and the migration lineage is reset to a fresh V2 baseline (Clean-Slate D1, D3, D6).
6. **Lab V1 backend implementation**: V2 migrations on the fresh baseline, models, services, member/instructor/admin routes, tests for §28 (including "an identity with no Academy records becomes an active Lab member" and "Academy completion creates no Lab membership").
7. **Frontend** — replace the public Lab page (with legal review), member workspace, instructor views, admin screens.
8. **Documentation follow-ups**: retire `wolvs-lab-foundation.md`, `wolvs-lab-membership-lifecycle.md`, `wolvs-lab-frontend-handoff.md` and `product-write-path-policy.md` with the legacy code.

---

*End of WOLVS Lab Product Specification (V1).*
