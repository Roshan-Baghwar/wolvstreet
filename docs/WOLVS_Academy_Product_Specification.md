# WOLVS Academy — Product Specification (V1)

**Status:** Product/domain specification — Phase 2, Task 05
**Derives from:** [WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md](WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md) (source of truth, v2.1)
**Related:** [identity-and-authentication.md](identity-and-authentication.md),
[identity-product-participant-boundary.md](identity-product-participant-boundary.md),
[authorization-boundaries.md](authorization-boundaries.md),
[product-write-path-policy.md](archive/product-write-path-policy.md)
**Baseline inspected:** `dev` at `54117bf` (after Phase 2 Tasks 01–04)

> This is a specification, not an implementation. It defines what WOLVS Academy
> V1 is, who uses it, what it owns, its entities, lifecycles and business rules,
> and how the existing codebase maps onto it. Database design, API contracts and
> the legacy migration strategy are separate follow-up tasks (§27–§28). Nothing
> in this document changes production behaviour.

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
> the legacy paid-programme model (`Student`, `Cohort`, `Enrollment`,
> `AcademyEnrollmentTerm`, legacy sessions/attendance, course-fee billing, the
> Academy `Product`, per-enrollment consent) is **retired completely**. It is not
> preserved as history and has no compatibility obligation. Where this
> specification originally said "DEPRECATE", "read-mostly legacy history" or
> "preserved", the amended wording below applies. The v2 Academy product
> behaviour in §2–§21 and §24–§25 is unchanged.

> **OQ-4 contract agreed (Issue #106, 2026-10-10); implemented end to end
> (backend Slices A–C, frontend Slices D-a and D-b).** The registration
> participation acknowledgement is specified in §9.9.
> - **The backend** enforces it: policy discovery, event coverage,
>   acknowledgement evidence recorded with each registration, and admin
>   refusal.
> - **The frontend** has the Register action (shown only while registration
>   is open) and the acknowledgement form at `/my-academy/register/:slug`.
>
> The current development draft of the wording is in §9.9.9:
> unversioned, not legally reviewed and not published. No production policy
> version is configured.
> - **Development and test** implementation may proceed against that draft,
>   under a scoped implementation handoff and the draft mode of §9.9.3 (a
>   `draft-` policy identifier, development and test only; approved in
>   Issue #106).
> - **A production policy version, publication and live registration**
>   remain blocked on legal review and Roshan's final approval.

> **Admin console status (updated 2026-10-11; supersedes the 2026-10-10
> correction).** The legacy admin console was removed in the September 2026
> C3 frontend reset. A V2 Academy admin console has since been built, frontend
> only, over the ADMIN-only API under `/academy/admin` (`get_current_admin`)
> (Issue #106 Milestones B-1 to B-3).
> - **Built:** events (list, create, edit), sessions, the publish, cancel and
>   complete lifecycle, and a read-only registration roster.
> - **API only:** registration actions, attendance, resources and reports.
>   Hosts and tags have no backend model yet.
> - **Initial scope (Issue #144, 2026-10-14):** attendance, registration
>   cancel and promote, and resources get admin screens in Gate F
>   (milestone A-2); hosts, the participant directory and reports are
>   deferred. See *Initial-scope exit gates* after §24.
>
> Where the statements below describe screens beyond this, they describe the
> target. See §6.3 and §18.

### How to read decision labels

Every non-trivial statement is tagged with where its authority comes from:

| Tag | Meaning |
|---|---|
| **[v2]** | Established by Product Architecture v2. Not open for re-decision here. |
| **[repo]** | Established by committed Phase 2 decisions / code (Tasks 01–04). |
| **[assumption]** | A reasonable implementation assumption made by this spec. Can be changed by product review without contradicting v2. |
| **[open]** | A genuinely unresolved product/business decision, listed in §26. The spec states a recommended default so engineering is not blocked, but it must be confirmed. |
| **[decided]** | Settled by an explicit product owner decision recorded in a discussion issue. Its implementation status is stated next to it. |

---

## 1. Purpose

1. Define WOLVS Academy V1 precisely enough that a future engineer can design
   its database model and API without guessing basic product behaviour.
2. Replace the legacy "paid three-month programme" Academy with the v2 model:
   **Participants → Events → Sessions → Registrations → Attendance → Resources**. **[v2 §6]**
3. Classify every existing Academy-related component as Keep / Modify /
   Replace / Deprecate / Future (§22–§23) so the migration task has a map.
4. Make the Academy ↔ Lab and identity ↔ participation ↔ authorisation
   boundaries explicit and testable.

---

## 2. Product Definition

**WOLVS Academy is the open educational layer of WOLVSTREET.** **[v2 §3.2]**

It provides professional financial and market education to the public. It is
**fundamentally free** and **digital-first**. **[v2 §3.2, §4]**

Academy exists to be WOLVSTREET's:

- public educational institution
- knowledge-distribution and content engine
- trust-building mechanism
- community entry point and long-term public presence
- talent-discovery mechanism
- natural (not mandatory) discovery path toward WOLVS Lab **[v2 §3.2, §7, §52]**

Core question Academy answers: **"What should I learn?"** — in contrast to Lab's
"Can I actually develop the capability to operate professionally?" **[v2 §1, §8]**

Core principle: **"Education should not require someone to buy into WOLVSTREET
first."** **[v2 §3.2]**

### 2.1 What Academy V1 is, concretely

A system in which WOLVSTREET operations staff publish **educational events**
(open sessions, workshops, weekend bootcamps, intensive bootcamps), each made
of one or more scheduled **sessions** delivered online, physically or both.
People **register** for events for free, **attend** sessions, and access the
**resources** attached to them. Operations staff run the whole thing through
ADMIN-only operations. The target is admin screens on the C3 frontend; today
only the `/academy/admin` API exists (§18).

### 2.2 What Academy is not

Academy must not become **[v2 §2, §41]**:

- a traditional paid coaching institute or Monday–Friday classroom system
- a conventional LMS or video-course engine
- a certificate-selling or exam system
- an aggressive Lab conversion funnel
- a signal service, brokerage, prop firm, or payout programme
- a gamified platform (XP, streaks, leaderboards)

---

## 3. Product Principles

| # | Principle | Source |
|---|---|---|
| P1 | **Free.** Ordinary Academy participation carries no fee, billing order, payment or subscription. | [v2 §3.2] |
| P2 | **Open.** Public content (event listings, event details, public resources) needs no account. | [v2 §3.2] |
| P3 | **Digital-first.** Online delivery is the default; physical delivery is occasional and uses professional infrastructure, not a branch network. | [v2 §4, §5] |
| P4 | **Events, not classes.** Academy is organised around educational events, not enrolment in a course term. | [v2 §4.2, §6] |
| P5 | **Registration ≠ attendance.** They are separate facts recorded separately. | [v2 §6] |
| P6 | **Identity is canonical and external.** Who a person is comes from `UserAccount`; Academy only owns what that person does in Academy. | [repo] |
| P7 | **No mandatory funnel.** Academy participation creates no Lab/Floor relationship and is not a prerequisite for them. | [v2 §7, §28, §40] |
| P8 | **Measure engagement, not consumption vanity.** Metrics are participants, attendance, returning participants — not "videos watched". | [v2 §55] |
| P9 | **Build capability, not dependency.** Content teaches process and risk; nothing in Academy tells people which trade to take. | [v2 §2, §41] |
| P10 | **Do not build future complexity early.** No LMS, simulation, market data, AI, or certification engine in V1. | [v2 §44, §45] |

---

## 4. Target Users

### 4.1 Personas

| Persona | Description | Authenticated? |
|---|---|---|
| **Public visitor** | Anyone browsing WOLVSTREET. Discovers Academy, reads event listings and public material. | No |
| **Authenticated platform user** | Has an ACTIVE `UserAccount`. May or may not have ever engaged with Academy. | Yes |
| **Academy participant** | An authenticated user who has an Academy participant record (created on first registration, §12). Registers, attends, accesses registrant resources, sees own history. | Yes |
| **Academy host / instructor** | The person presenting an event or session. May be WOLVSTREET staff, a mentor, or an external guest speaker. | V1: not required (§12.5, §19) |
| **Academy operations / admin** | WOLVSTREET staff who create events, manage sessions, registrations, attendance and resources. | Yes (ADMIN) |

### 4.2 Mapping personas to the existing platform architecture

Three independent axes, never collapsed **[repo]**:

```
Identity        UserAccount (ACTIVE / DISABLED)                 app/models/identity.py
Authorisation   UserRole: MEMBER | STAFF | MENTOR | ADMIN        app/core/deps.py
Participation   Academy participant record (Academy-owned)      proposed, §12
```

| Persona | Identity | Platform role | Academy participation |
|---|---|---|---|
| Public visitor | none | none | none |
| Authenticated platform user | ACTIVE `UserAccount` | any (typically MEMBER) | none required |
| Academy participant | ACTIVE `UserAccount` | **irrelevant** — roles grant no Academy participation and are not required for it | Academy participant record |
| Host / instructor | `UserAccount` if internal; free-text name if external guest | none required in V1 (STAFF or MENTOR typical) | host assignment on event/session (§12.5), not participation |
| Operations / admin | ACTIVE `UserAccount` | **ADMIN** in V1 (see §19 for STAFF) | none |

**No new global platform roles are introduced.** **[assumption]** "Academy
participant" and "Academy host" are Academy-domain relationships, not platform
roles. A MEMBER role does not make someone an Academy participant, and an ADMIN
can also be an Academy participant if they register for an event.

---

## 5. User Journeys

### J1 — Discover and learn publicly (no account)

1. Visitor lands on `/academy` from search, social media, a referral or Academy content.
2. Browses upcoming published events; filters by type / delivery mode.
3. Opens an event detail page: description, type, schedule of sessions, delivery
   mode, host, capacity state ("places available" / "full — join waitlist" /
   "registration closed"), public resources.
4. Downloads/reads any **public** resources without signing in.

### J2 — Register for a free event

1. From event detail, visitor chooses **Register**.
2. If not signed in, they `Continue with WOLVSTREET`: an existing user signs
   in; a new user creates a WOLVSTREET account (not an Academy account) and
   verifies their email, then the registration continues. Authentication is
   contextual to this action, not a global site signup (Product Architecture
   v2 §48.1; §26 OQ-1).
3. System checks the event is published, registration window open, not cancelled/completed.
   The event must also be covered by the participation policy and online,
   and the participant must explicitly acknowledge the policy's currently
   published version (OQ-4, §9.9; backend implemented, frontend not yet).
4. On first ever registration, an Academy participant record is created for the user (§12).
5. If capacity remains → registration **CONFIRMED**. If full and the event has
   a waitlist → **WAITLISTED**. Otherwise registration is refused with a clear reason.
6. Participant sees the event in **My Academy** with session schedule; online
   join details become visible to them (confirmed registrants only).

### J3 — Attend

1. Participant joins the online session (link) or arrives at the physical venue.
2. Operations staff record attendance per session (ATTENDED / PARTIAL / ABSENT).
3. Participant can later see their attendance history.

### J4 — Access post-session resources

1. After a session, staff attach resources (slides, worksheet, recording link).
2. Resources marked **registrants-only** are visible to that event's confirmed
   registrants; **public** resources are visible to everyone.

### J5 — Cancel a registration

1. Participant cancels from **My Academy** before the event ends.
2. Registration becomes **CANCELLED**; the place is freed. Staff may promote a
   waitlisted participant (§9.5).

### J6 — Multi-session programme (e.g. weekend or intensive bootcamp)

1. One registration covers the whole event and all its sessions.
2. Attendance is recorded per session; event-level participation is derived
   (e.g. "attended 4 of 5 sessions").

### J7 — Operations runs an event

1. Staff create an event in **DRAFT**, add sessions, hosts, capacity, delivery details.
2. Staff **publish** it; it appears publicly.
3. Staff monitor registrations, manage the waitlist, adjust capacity.
4. Staff record attendance per session, attach resources.
5. Staff reschedule or cancel sessions, or cancel the whole event, if required.
6. After all sessions are completed or cancelled, staff mark the event **COMPLETED**.

### J8 — Natural discovery of Lab (non-mandatory)

1. An Academy participant who wants structured development may follow a
   neutral informational link to WOLVS Lab.
2. Nothing in Academy creates, gates, or pre-fills Lab membership. **[v2 §7]**

---

## 6. Academy Information Architecture

### 6.1 Public (unauthenticated)

```
/academy                         Academy landing: purpose, principles, upcoming events, content pillars
/academy/events                  Upcoming published events (filter: type, delivery mode, date)
/academy/events/{slug}           Event detail: sessions, host(s), delivery, capacity state, public resources, Register CTA
/academy/events/past             (optional) Completed events with public resources/recordings
```

### 6.2 Authenticated participant ("My Academy")

```
/academy/me                      Overview: upcoming sessions, active registrations
/academy/me/events               My registrations (upcoming / past / cancelled)
/academy/me/events/{id}          My view of an event: schedule, join details, my attendance, registrant resources
/academy/me/history              Attendance history and events attended
/academy/me/profile              Academy profile (Academy-owned fields only, §12.3); identity data read from UserAccount
```

### 6.3 Admin (target admin screens, `/admin/...`; partly built)

The routes below are the intended information architecture. Built so far
(Issue #106 B-1 to B-3):
- `/admin/academy/events`, with `/new` and `/{id}/edit`;
- `/admin/academy/events/{id}`, with the event's details, publication and
  lifecycle, its sessions, and a read-only registration roster;
- session create and edit.

Hosts, resources, attendance and the summary are not built (see the status
note at the top of this document). In the initial scope agreed in Issue #144,
attendance, resources and registration actions are in Gate F (milestone A-2);
hosts, the participant directory and reports are deferred (*Initial-scope
exit gates*, after §24).

```
/admin/academy/events            Event list (all states), create
/admin/academy/events/{id}       Event workspace: details, publication, sessions, hosts, resources, registrations, attendance, summary
/admin/academy/sessions/{id}     Session detail: schedule, delivery, attendance roster
/admin/academy/participants      Participant directory
/admin/academy/participants/{id} Participant: registrations, attendance history, identity link
/admin/academy/reports           Basic reporting (§18.7)
```

Route names are illustrative, not API contracts. Frontend work is out of scope
for this task. **[assumption]**

---

## 7. Event Model

### 7.1 Definition

An **Event** is a published educational offering: an open session, workshop,
weekend bootcamp, intensive bootcamp, or other educational programme. **[v2 §4.2, §6]**
It is the unit people discover, register for, and talk about ("I attended the
Risk Management Weekend").

An event has **one or more sessions** (§8). A single 90-minute open session is
an event with exactly one session. A weekend bootcamp is one event with (for
example) two sessions. There is no event without at least one session at
publication time.

### 7.2 Attributes (conceptual)

| Attribute | Rule | Tag |
|---|---|---|
| `id` | UUID | [assumption] |
| `slug` | Unique, URL-safe, stable after publication | [assumption] |
| `title` | Required, ≤ 200 chars | [assumption] |
| `summary` | Short public description (listing card), ≤ 500 chars | [assumption] |
| `description` | Long public description (Markdown/plain text) | [assumption] |
| `event_type` | Enum, §13 | [v2 §4.2] |
| `status` | Lifecycle, §7.3 | [assumption] |
| `delivery_mode` | `ONLINE` \| `PHYSICAL` \| `HYBRID` — the event's advertised mode; each session carries its own delivery details | [v2 §4.2 "fully online or occasionally physical"] |
| `capacity` | Optional positive integer; `NULL` = unlimited. Counts **confirmed** registrations only | [assumption] |
| `waitlist_enabled` | Boolean; only meaningful with a capacity | [assumption] |
| `registration_opens_at` | Optional UTC instant; `NULL` = opens on publication | [assumption] |
| `registration_closes_at` | Optional UTC instant; `NULL` = closes at the start of the first scheduled session | [assumption] |
| `participation_policy` | Nullable. One V1 value: `academy_participation`, online events only. `NULL` = the event is not cleared for registration (§9.9.2). **Column and admin/public API implemented** (Backend Slice B); registration enforcement not yet | [decided, OQ-4] |
| `timezone` | IANA display timezone for the event (e.g. `Asia/Kolkata`); sessions may override | [assumption, consistent with appointments] |
| `hosts` | Zero or more host assignments (§12.5) | [assumption] |
| `topic tags` | Optional free classification (Market Education, Risk, Research, Process, Professional Development) | [v2 §51] — see OQ-9 |
| `published_at`, `cancelled_at`, `completed_at` | Server-derived timestamps | [assumption] |
| `cancellation_reason` | Required when cancelled, ≤ 500 chars, public-safe | [assumption] |
| `created_by`, `updated_by` | `UserAccount.id` of the operator | [repo pattern] |
| `created_at`, `updated_at` | Server-derived | [repo pattern] |

Deliberately **absent**: price, fee, product, billing cycle, cohort, duration
in months, certificate flag, evaluation linkage. **[v2 §3.2]**

### 7.3 Event lifecycle

```
            publish                     complete
  DRAFT ─────────────▶ PUBLISHED ─────────────────▶ COMPLETED   (terminal)
    ▲        │              │
    └────────┘              │ cancel
   unpublish (only if       ▼
   no registrations ever) CANCELLED                              (terminal)
    │
    └── delete (DRAFT only, never published)
```

| State | Public visibility | Registration | Notes |
|---|---|---|---|
| `DRAFT` | Hidden | Closed | Freely editable. May be deleted if never published. |
| `PUBLISHED` | Visible | Open within the registration window, subject to capacity | Main operating state. |
| `CANCELLED` | Visible with "Cancelled" and reason (so registrants who follow a link understand) | Closed | Terminal. Registrations/attendance history retained. |
| `COMPLETED` | Visible as a past event | Closed | Terminal. Allowed only when no session is still `SCHEDULED`. |

**Derived, not stored** **[assumption]**: "upcoming" (published, first session
in the future), "in progress / ongoing" (published, first session started, not
completed), "registration open" (published, inside window, not full or
waitlist available). Storing these would drift from the session schedule.

**Unpublish**: `PUBLISHED → DRAFT` is allowed only while the event has never had
a registration. Once any registration exists, hiding an event would strand
registrants; staff must cancel instead. **[assumption]**

**Postponement** is not a separate state. A postponed event keeps its status
and has its sessions rescheduled (§8.4); if a new date is unknown, sessions are
cancelled and new ones added later, or the event is cancelled. **[assumption]** — see OQ-8.

### 7.4 Event editing rules

- `DRAFT`: all fields editable.
- `PUBLISHED`: title, summary, description, hosts, resources, registration
  window and capacity editable; `event_type` and `delivery_mode` editable only
  while no registration exists **[assumption]**; `slug` immutable.
- Capacity may be **increased** at any time. It may be **decreased** only to a
  value ≥ the current confirmed count (no automatic bumping of confirmed
  registrants). **[assumption]**
- `CANCELLED` / `COMPLETED`: read-only, except attaching resources to a
  completed event (e.g. a recording added afterwards). **[assumption]**

---

## 8. Session Model

### 8.1 Definition

A **Session** is one scheduled occurrence belonging to exactly one event. It
has a start and an end, a delivery mode and location/join details, optional
host(s), attendance records, and optional resources. **[v2 §6]**

```
Event: "Risk Management Weekend" (WEEKEND_BOOTCAMP)
 ├── Session 1  Sat 10:00–13:00 IST   "Risk per trade & position sizing"
 └── Session 2  Sun 10:00–13:00 IST   "Drawdown & portfolio risk"

Event: "Understanding Market Structure" (OPEN_SESSION)
 └── Session 1  Wed 19:00–20:30 IST
```

A session never exists without an event, and never moves between events.
**[assumption]**

### 8.2 Attributes (conceptual)

| Attribute | Rule | Tag |
|---|---|---|
| `id` | UUID | [assumption] |
| `event_id` | Required, immutable | [assumption] |
| `title` | Optional; defaults to event title in display | [assumption] |
| `description` | Optional agenda | [assumption] |
| `sequence` | Display order; derived from `starts_at` by default, explicit integer allowed for ties | [assumption] |
| `starts_at`, `ends_at` | UTC instants; `ends_at > starts_at` (DB check constraint) | [assumption] |
| `timezone` | IANA display timezone; defaults to the event's | [assumption] |
| `delivery_mode` | `ONLINE` \| `PHYSICAL` \| `HYBRID`; must be compatible with the event's mode (e.g. an `ONLINE` event cannot contain a `PHYSICAL` session) | [assumption] |
| `venue_name`, `venue_address` | Required for PHYSICAL/HYBRID; free text in V1 (no Financial Centre entity) | [assumption; v2 §5, §29 → FUTURE] |
| `join_url` | For ONLINE/HYBRID; **visible only to confirmed registrants and admins** | [assumption] |
| `join_instructions` | Optional, same visibility as `join_url` | [assumption] |
| `status` | Lifecycle, §8.3 | [assumption] |
| `hosts` | Optional session-level host assignments; fall back to event hosts | [assumption] |
| `cancellation_reason` | Required when cancelled | [assumption] |
| `created_at`, `updated_at`, `created_by`, `updated_by` | Server-derived | [repo pattern] |

**Session capacity is not modelled in V1.** Registration is event-level (§9.1),
so the event capacity is the binding constraint; a physical venue smaller than
the event capacity is handled by setting the event capacity to the smallest
venue. **[assumption]** — revisit only if session-level registration is introduced (FUTURE).

### 8.3 Session lifecycle

```
  SCHEDULED ──complete──▶ COMPLETED   (terminal)
      │
      └──────cancel─────▶ CANCELLED   (terminal)
```

| State | Attendance | Notes |
|---|---|---|
| `SCHEDULED` | May be recorded once `starts_at` has passed | Times/delivery editable (reschedule) |
| `COMPLETED` | May still be recorded/corrected (late roster entry) | Times immutable |
| `CANCELLED` | Cannot be recorded | Reason required; kept for history |

A session is not auto-completed by time; staff complete it (or a later
reconciliation job may, see OQ-10). Attendance recording before `starts_at` is
refused. **[assumption]**

> **Decided, not implemented (Issue #144, 2026-10-14).** Completing a session
> before its scheduled `starts_at` will be refused by the backend; once the
> session has started, staff complete it manually. Today
> `POST /academy/admin/sessions/{id}/complete` has no time check
> (`backend/app/services/academy_events.py`); the guard is planned for
> milestone A-2. This keeps completion manual and does **not** answer OQ-10
> (auto-completion), which stays open.

### 8.4 Rescheduling

- A `SCHEDULED` session is rescheduled by editing `starts_at`/`ends_at` (and
  optionally delivery details) **in place**. **[assumption]** Unlike admission
  appointments (append-only reschedule), a session's identity matters to its
  attendance and resources; creating a new row would split them.
- A session that already has attendance recorded cannot be rescheduled. **[assumption]**
- Rescheduling does not change registrations. Participants who can no longer
  attend may cancel their registration.
- Each reschedule is recorded in an Academy audit/event log (actor, old and new
  times). Whether V1 needs a dedicated table or `updated_*` columns suffice is a
  design-task decision. **[assumption]**
- Notifying registrants of a reschedule depends on OQ-5 (notifications).

### 8.5 Event ↔ session consistency rules

- An event cannot be published with zero `SCHEDULED` sessions.
- Adding sessions to a `PUBLISHED` event is allowed (e.g. a follow-up session).
- Cancelling the last remaining `SCHEDULED` session of a published event does
  **not** auto-cancel the event; staff choose to add sessions, complete, or cancel it.
- Cancelling an event cancels all of its `SCHEDULED` sessions in the same
  transaction; `COMPLETED` sessions keep their status and attendance.
- The event's date range shown publicly is derived from its non-cancelled sessions.

---

## 9. Registration Model

### 9.1 Definition and level

A **Registration** records that a participant has signed up for an event.
Registration is **event-level**: one registration covers every session of that
event. **[assumption]** This matches v2's entity list ("Registration — a
person's registration for an event", §6) and keeps single-session events
(the most common case) trivial. Session-level registration (pick-and-choose
sessions) is FUTURE.

### 9.2 Who can register

- Any authenticated user with an **ACTIVE** `UserAccount`. **[repo]** (disabled
  accounts are rejected at authentication, 401.)
- Platform roles are irrelevant. **[repo]**
- The event must be `PUBLISHED`, the current time must be inside the
  registration window, and the event must not be `CANCELLED`/`COMPLETED`.
- No eligibility, payment, consent PDF, Lab or Floor relationship is required. **[v2 §3.2]**
- The event must be covered by the participation policy, and the participant
  must acknowledge its currently published version themself (OQ-4, §9.9).
  **[decided; implemented in the backend]**
- Registration requires a WOLVSTREET identity; there is no guest (email-only)
  registration (**OQ-1**, resolved at the identity level).

### 9.3 Attributes (conceptual)

| Attribute | Rule |
|---|---|
| `id` | UUID |
| `event_id` | Required |
| `participant_id` | Required → Academy participant record (§12) |
| `status` | §9.4 |
| `registered_at` | First registration instant (server) |
| `confirmed_at` | When it last became `CONFIRMED` |
| `waitlisted_at` | When it last became `WAITLISTED` |
| `cancelled_at` | When it last became `CANCELLED` |
| `cancelled_by` | `PARTICIPANT` \| `ADMIN` (+ admin `UserAccount.id` when admin) |
| `cancellation_reason` | Optional (participant), required (admin), ≤ 500 chars |
| `source` | `SELF_SERVICE` \| `ADMIN` (who created it) |
| *(acknowledgement evidence)* | Not a column on the registration. Append-only `academy_registration_acknowledgement` rows (§9.9.7). **Implemented** (Slice C) |
| `created_at`, `updated_at` | Server |

**Uniqueness**: exactly **one registration row per (event, participant)**,
enforced by a database unique constraint. **[assumption]** Re-registering after
cancellation re-activates the same row (status and the relevant timestamp are
updated). This makes duplicate behaviour deterministic and avoids counting the
same person twice. Full per-transition history, if needed, belongs in the
Academy audit log, not in duplicate registration rows.

### 9.4 Registration lifecycle

```
                    capacity available
   (register) ─────────────────────────────▶ CONFIRMED ◀──┐
       │                                       │   ▲      │ promote (admin,
       │ full + waitlist_enabled               │   │      │ capacity available)
       └──────────────▶ WAITLISTED ────────────┼───┘──────┘
                           │                   │
                           │ cancel            │ cancel
                           ▼                   ▼
                        CANCELLED ◀────────────┘
                           │
                           └── re-register (same row) → CONFIRMED or WAITLISTED
```

| State | Counts against capacity | Sees join details / registrant resources |
|---|---|---|
| `CONFIRMED` | Yes | Yes |
| `WAITLISTED` | No | No (sees event, schedule, own position is optional) |
| `CANCELLED` | No | No |

A **PENDING / approval** state is deliberately **not** included. Academy is
open; nothing in v2 requires application review for Academy events. **[assumption]**
If intensive bootcamps later need selection (OQ-3), add it as an explicit
event-level registration policy then.

### 9.5 Capacity and waitlist rules

1. Confirmed count ≤ capacity at all times (when capacity is set). Capacity
   checks and the insert/transition happen in one transaction with the event
   row locked (`SELECT … FOR UPDATE`), the same serialisation pattern the
   codebase already uses for Lab enrolment creation. **[repo pattern]**
2. When full: if `waitlist_enabled`, the new registration is `WAITLISTED`;
   otherwise it is refused (`409`, reason `academy_event_full`).
3. When a confirmed registration is cancelled or capacity increases, **no
   automatic promotion** happens in V1. Staff promote waitlisted participants
   explicitly (FIFO by `waitlisted_at` is the recommended ordering shown in the
   admin UI). **[assumption]** — automatic promotion requires notifications (OQ-5).
4. Staff may add a participant directly (source `ADMIN`); the same capacity rule
   applies. Exceeding capacity requires raising capacity first (explicit,
   auditable). **[assumption]** *Superseded by the OQ-4 contract (§9.9.6):
   admin-assisted registration is unavailable in V1, because an administrator
   cannot acknowledge on a participant's behalf.* **[decided; implemented]**

### 9.6 Duplicate registration behaviour

| Existing row state | New register request | Result |
|---|---|---|
| none | register | Create `CONFIRMED` or `WAITLISTED` (or refuse if full without waitlist) |
| `CONFIRMED` | register | **Idempotent**: return existing registration, `200`, no change |
| `WAITLISTED` | register | **Idempotent**: return existing registration, `200`, no change |
| `CANCELLED` | register | Re-activate same row → `CONFIRMED` or `WAITLISTED` by current capacity |

Concurrent duplicate requests are resolved by the unique constraint plus the
event row lock; the loser returns the winner's row. **[assumption]**

Under the OQ-4 contract, every request must still pass the policy and version
checks (§9.9.4). A duplicate records no new acknowledgement, and a
re-activation records a new one (§9.9.5). **[decided; implemented]**

### 9.7 Cancellation and withdrawal

- **Participant cancellation**: allowed while status is `CONFIRMED`/`WAITLISTED`
  and the event is not `COMPLETED`/`CANCELLED`. "Withdrawal" mid-programme (after
  some sessions) is the same operation — attendance already recorded is kept. **[assumption]**
- **Admin removal**: sets `CANCELLED` with `cancelled_by = ADMIN` and a required
  reason (e.g. conduct). **[assumption]**
- **Event cancellation**: registrations are **not** individually rewritten; the
  event's `CANCELLED` status governs. Registrant-facing views show "Event
  cancelled". **[assumption]** This keeps the registrant's own status truthful
  ("I was confirmed") and avoids a mass-update.
- Registrations are never hard-deleted. **[assumption]**

### 9.8 Payment

**There is no payment concept in Academy V1 registration.** No BillingOrder,
Payment, Product, fee snapshot, refund, or gateway link. **[v2 §3.2]** Existing
paid-Academy infrastructure is legacy (§22–§23). If WOLVSTREET ever charges for
a specific Academy programme (OQ-2), that is a new, explicit product decision
and must not be re-introduced by re-using the legacy course-fee path.

### 9.9 Participation acknowledgement (OQ-4 contract)

> **Status: AGREED CONTRACT; IMPLEMENTED (backend and frontend).** These decisions were
> settled in [Issue #106](https://github.com/Roshan-Baghwar/wolvstreet/issues/106)
> (2026-10-10). The backend implements them in three slices:
> - **Slice A:** policy configuration and discovery.
> - **Slice B:** event coverage.
> - **Slice C:** acknowledgement evidence, registration enforcement and admin
>   refusal; revision `91f916993193`.
>
> The **frontend** is implemented in two slices:
> - **Slice D-a:** registration availability, policy discovery and the
>   version-keyed wording module.
> - **Slice D-b:** the registration destination `/my-academy/register/:slug`,
>   the Register action as an intent-bearing entry, D-18 resumption and the
>   acknowledgement form.
>
> Development and test may exercise the unversioned §9.9.9 draft through the
> **draft mode** of §9.9.3: a `draft-` policy identifier, accepted only in
> explicitly `development` or `test` environments.
>
> **Production stays fail-closed.** Assigning a production policy version,
> publishing it and enabling live registration remain blocked on legal review
> and Roshan's final approval.
>
> This section authorizes no configured production policy version. It
> resolves Academy OQ-4 and is not a Layer 1 decision (there is no D-54).

#### 9.9.1 What is recorded

- A participant's own explicit acknowledgement of **one published version of
  the Academy participation policy**: the event's participation requirements
  and the relevant risk disclosure. It's recorded against **one
  registration** when that registration is created or re-activated.
- It is Academy-owned. It is **not** `legal_consent`: that table holds the
  account-level Terms and Privacy consent in the identity domain. Identity
  code still imports no Academy module.
- It is not a signature, and no document is stored. The evidence is which
  version was acknowledged, and when.

#### 9.9.2 Which events: explicit coverage, fail closed

- `academy_event.participation_policy` is nullable. Its only V1 value is
  `academy_participation`, the shared policy.
- `NULL` means **registration is not available** for the event, through any
  path. Enforced since Slice C.
- **Scope (Issue #106):** The V1 `academy_participation` coverage is for
  eligible free, online-only educational events. Physical and hybrid events
  may be offered, but require separate policy/requirements review before this
  coverage can be applied.
- **Delivery-mode invariant:** non-null coverage requires
  `delivery_mode = ONLINE`. The service refuses coverage on a `PHYSICAL` or
  `HYBRID` event, and refuses moving a covered event off `ONLINE` unless the
  same edit clears coverage. Both use the existing
  `422 academy_invalid_event_settings`. The database CHECK
  `ck_academy_event_participation_policy_online` backs this up. It isn't a
  ban on physical or hybrid events: they stay valid and publishable,
  uncovered.
- Setting the key is an administrator's explicit statement that the event's
  requirements and relevant risks are **genuinely covered** by the shared
  wording. The one key is **not** a blanket approval. An event whose
  requirements or risks differ materially stays `NULL` and cannot open. Event-specific
  policies are a future extension, such as a second key with its own wording
  and versions. This contract doesn't specify one.
- The admin event create/edit API accepts the field. Clearing it later closes
  new registrations and leaves existing registrations and their evidence
  untouched. Event edits are not audited today, and this contract doesn't
  add auditing.
- Public event responses expose `participation_policy` (the key or `null`),
  so a page can show that registration is unavailable without attempting it.
- **Implemented (Backend Slice B, Issue #106):** the column (revision
  `1a3c9ef407e6`, no backfill: existing events are `NULL`), the
  delivery-mode invariant, the admin create/edit field (explicit `null`
  clears coverage, omission keeps it) and the field in public and admin
  event responses. Publication doesn't require coverage.
- **The Slice B interim gap is closed (Slice C).** Registration now enforces
  event coverage (non-`NULL`, online-only) and the published policy version.
  `registration_open` uses **the same event-level predicate** as the
  registration endpoint:
  - a published policy version;
  - a `PUBLISHED` event;
  - covered;
  - `ONLINE`;
  - inside its window.

  The two cannot drift. A submitted-version mismatch is per request, so it
  isn't part of the flag; it's a request-time
  `409 academy_policy_version_mismatch`. Clearing coverage never cancels or
  changes existing registrations or their evidence.

#### 9.9.3 Version source, wording, publication and withdrawal

- **Accepted version (authoritative):** the backend setting
  `ACADEMY_PARTICIPATION_POLICY_VERSION` (default empty), the same pattern as
  `TERMS_OF_SERVICE_VERSION`. The value is an opaque identifier, non-blank and
  at most 64 characters (for example `2026-11-01`), compared by exact string
  equality.
- **Wording:** immutable, version-keyed frontend content in the repository,
  reviewed through a PR. Git therefore records the exact text of every
  version. Old versions stay available so past evidence can be interpreted.
  They are never edited or deleted. **A version identifier is never reused
  for different text.** This is an operational rule; code cannot enforce it.
- **Safe rollout order:**
  1. Merge and deploy frontend content that knows the new version.
  2. Only then set the backend setting to publish it.

  The discovery response is `no-store`.
- **Unknown version (frontend):** if the client doesn't know the version it's
  given, it fails closed. It doesn't show the form, doesn't show substitute
  wording, and never submits another version. The page never displays one
  text and submits a different version.
- **Withdrawal:** unset the setting. New registrations stop (`503`).
  Existing registrations, cancellations, attendance, resources and evidence
  are unaffected. Nothing is deleted or rewritten.
- **A new version** applies to new registrations and re-activations only.
  Existing evidence is immutable.
- **V1 rule: no forced re-acknowledgement.** Active registrations are not
  sent through acknowledgement again when the version changes. This is a V1
  product rule, not a guarantee that future changes can never require
  renewal. If a future material change makes existing acknowledgements
  insufficient, the changed requirements cannot be applied on the strength of
  the old evidence. An explicit policy and implementation decision must come
  first.
- No live policy version is configured until its exact wording has been
  reviewed.

**Draft mode (development and test only).** This is a bounded exception,
approved by Roshan in
[Issue #106](https://github.com/Roshan-Baghwar/wolvstreet/issues/106) on
2026-10-10, so the unreviewed §9.9.9 draft can be exercised without spending
a permanent version. It isn't implemented, and it changes no production
behaviour.

1. **Draft identifiers.** An identifier that begins with the exact,
   case-sensitive prefix `draft-` (for example `draft-2026-10-10`) is a
   mutable development-draft identifier:
   - it may map to the current, still-changing §9.9.9 draft text;
   - it is exempt from the immutability and never-reuse rules above.

   Every identifier without that prefix stays fully subject to those rules.

   **Frontend narrowing (Issue #106 Slice D-b).** The frontend maps exactly
   one draft identifier, `draft-academy-participation`, to the draft text,
   and only in development builds. Any other identifier, `draft-` or not, is
   unknown to it and fails closed: no wording, no acknowledgement, nothing
   submitted. Development and test configuration must use that identifier.
   This narrows the frontend's use of the rule; the backend contract is
   unchanged.
2. **Environment boundary.** A configured
   `ACADEMY_PARTICIPATION_POLICY_VERSION` beginning with `draft-` is
   permitted only when `ENVIRONMENT` is explicitly set to exactly
   `development` or `test`. Deployment/startup validation rejects it for:
   - `staging`;
   - `production`;
   - a missing or empty environment;
   - any unrecognized environment.

   "Explicitly set" follows the existing local SMTP provider envelope: the
   `development` default applied when `ENVIRONMENT` is absent does not count.
   **This check is an environment-label guard only. It does not guarantee
   database isolation** (point 7).
3. **Production stays fail-closed.** While the policy version is empty,
   discovery returns `503 academy_registration_unavailable`. Draft mode
   assigns no production version, and it doesn't publish or approve the
   wording.
4. **Visible draft state.** A frontend that renders draft content must
   visibly identify it as an unreviewed development draft. Unknown or
   mismatched versions still fail closed, with no fallback to other wording.
5. **Draft evidence is not policy evidence.** Acknowledgement rows recorded
   against a `draft-` identifier are development or test data only. They must
   never be represented as acknowledgement of an approved or published
   policy. No IP address or user agent is collected (unchanged, §9.9.7).
6. **Release gate unchanged.** Legal review and Roshan's final approval are
   still required before a fresh non-`draft-` version is assigned and
   published, or the live production registration flow is enabled.
7. **Database isolation (required deployment invariant).** A draft-mode
   deployment must use a physically or logically separate, non-production
   database. Production database credentials and permissions must not be
   available to it.
   - This is enforced by deployment and credential isolation, not by
     application startup validation. The `ENVIRONMENT` check in point 2
     catches a mislabelled environment, but it can't detect a development or
     test process that has been given production connection settings.
   - Point 5 ("draft evidence is not policy evidence") relies on this
     invariant holding.

#### 9.9.4 API shape (implemented: discovery in Slice A, registration in Slice C)

`GET /api/v1/academy/participation-policy`: public, identity-free,
`Cache-Control: no-store`.

- `200 {"policy": "academy_participation", "version": "<v>"}`
- `503 {"detail": {"code": "academy_registration_unavailable", "message": …}}`
  while no version is published

`POST /api/v1/academy/me/registrations` takes
`{event_id, participation_policy_version}`; the new field is required and
non-blank. Checks run in this order:

| # | Check | Failure |
|---|---|---|
| 1 | Body valid | `422` (the existing request-validation shape) |
| 2 | A policy version is published | `503 academy_registration_unavailable` |
| 3 | Event exists and is publicly visible | `404 academy_event_not_found` (existing). A `DRAFT` event is hidden by the public access boundary, so it's answered here as not found |
| 4 | The visible event is registrable: not `CANCELLED`/`COMPLETED`, `participation_policy` set, `ONLINE` | `409 academy_event_not_registrable` (existing code) |
| 5 | Submitted version equals the published version | `409 academy_policy_version_mismatch`. The client re-fetches the policy, shows that version's wording and asks again. No silent retry |
| 6 | Existing rules: window, active user, participant suspension, capacity/waitlist | Existing codes, unchanged |

Success codes are unchanged (`201` created, `200` returned or re-activated).
The participant registration response gains
`acknowledgement: {policy_version, acknowledged_at} | null`, the latest
evidence row. The admin registration view shows the same field, read-only.
New error codes: `academy_registration_unavailable`,
`academy_policy_version_mismatch` and
`academy_participant_acknowledgement_required` (§9.9.6). All follow the
existing `{"detail": {"code", "message"}}` convention, with 409 for state
conflicts.

#### 9.9.5 Registration edge cases

| Case | Behaviour |
|---|---|
| New registration (`CONFIRMED` or `WAITLISTED`) | One evidence row, in the same transaction as the registration. A refused request leaves nothing behind (no participant, registration or evidence row, as `register` already guarantees for participant rows) |
| Duplicate while `CONFIRMED`/`WAITLISTED` | Checks 1–5 still apply. The existing registration is returned unchanged, with **no** new evidence row |
| Duplicate after the published version changed (Issue #106) | With the **current** version: `200`, the registration unchanged, no new or rewritten evidence, and `acknowledgement` still shows the version originally acknowledged. With a **stale or unknown** version: `409 academy_policy_version_mismatch`, and nothing changes. The existing registration stays fully valid either way: no re-acknowledgement is forced (§9.9.3), and only a new request is checked against the current policy |
| Re-activation of a `CANCELLED` row (cancelled by participant or admin) | A new evidence row for the current version. Earlier rows are kept |
| Waitlist promotion (admin) | No new acknowledgement. The one recorded at registration applies |
| Cancellation | Evidence untouched |

#### 9.9.6 No admin bypass

- An administrator **cannot acknowledge on a participant's behalf**. No
  acknowledgement evidence is manufactured, and there is no nullable or
  source-based exemption. Self-service registration is the only path that
  obtains a participant's acknowledgement.
- Admin-assisted registration
  (`POST /academy/admin/events/{event_id}/registrations`, source `ADMIN`) is
  therefore **unavailable in V1**. The route stays and returns
  `409 academy_participant_acknowledgement_required` for every event, writing
  nothing. A refusal coded this way follows the existing Academy error
  convention (409 for a state conflict). If the implementation handoff
  instead removes the route, it must document the removal explicitly.
- There is no "created by an admin, awaiting the participant's
  acknowledgement" state in V1. That workflow would be a separately specified
  extension: a distinct, non-confirmed state that the participant completes
  themself.
- Admin cancellation, waitlist promotion and attendance are unchanged.
- **Operator path for a pilot:** event setup for a staff-controlled pilot uses
  a documented, access-controlled, auditable operator procedure. A small
  tested operator script is preferred over ad-hoc raw HTTP calls. This
  contract does not authorize building an admin UI or operator tooling.

#### 9.9.7 Durable evidence and migration (implemented, Slice C)

The table `academy_registration_acknowledgement` (revision `91f916993193`). It
is **append-only by application convention**: no application code updates or
deletes a row, and a structural test checks that. That isn't tamper-proofing
at the database level; no trigger or grant enforces it.

| Column | Rule |
|---|---|
| `id` | UUID primary key |
| `registration_id` | FK → `academy_registration`. No cascade (registrations are never hard-deleted, BR-26) |
| `policy` | The event's policy key at the time (`academy_participation`), reusing Slice B's `academyparticipationpolicy` type |
| `policy_version` | ≤ 64 characters, with at least one non-whitespace character. PostgreSQL enforces this with CHECK `policy_version ~ '[^[:space:]]'`, which treats empty, space-only, tab-only and newline-only values (any POSIX space character) as blank. Request validation is stricter still: it rejects Unicode-whitespace-only values (`str.strip`) before anything is stored |
| `acknowledged_at` | Set by the backend (`utc_now_naive()`, naive UTC), never by the client; no database default |

- Indexed on `(registration_id, acknowledged_at)`. No IP address or user
  agent, as with `legal_consent`. The actor is always the participant,
  derivable through registration → participant → `user_id`, which is unique
  and immutable.
- It's a separate table, not columns on `academy_registration`: re-activation
  adds evidence without overwriting earlier evidence, and there's no nullable
  exemption or backfill.
- **Migrations:**
  - `academy_event.participation_policy` was added by Backend Slice B
    (revision `1a3c9ef407e6`, enum `academyparticipationpolicy`, no backfill:
    existing events are `NULL`, with the online-only CHECK).
  - The evidence table is revision `91f916993193` (parent `1a3c9ef407e6`).
    Its downgrade drops only the table and its index, and keeps
    `academyparticipationpolicy`, which revision `1a3c9ef407e6` owns. The
    PostgreSQL migration suite covers it.
- **Retention:** evidence lives as long as its registration. Deleting an
  identity that ever became `ACTIVE` stays the deferred platform retention
  decision (OQ-20), as for `legal_consent`.

#### 9.9.8 Acceptance tests (implemented with Slices A–C)

1. Discovery returns `503 academy_registration_unavailable` with no version
   configured. With one configured, it returns `200` with exactly the
   configured key and version and `Cache-Control: no-store`.
2. Self-service registration returns:
   - `503` while unpublished;
   - `409 academy_event_not_registrable` on an uncovered event;
   - `409 academy_policy_version_mismatch` for a stale or unknown version.

   In none of these cases is a participant, registration or evidence row
   created.
3. A successful new registration commits exactly one evidence row carrying
   the published version, in the same transaction.
4. A duplicate active registration adds no row. A re-activation adds one and
   keeps earlier rows.
5. Waitlist promotion and cancellation leave evidence unchanged.
6. Admin `register_user` returns `409 academy_participant_acknowledgement_required`
   and writes nothing.
7. Changing the configured version doesn't alter existing rows. New
   registrations record the new version.
8. Clearing `participation_policy` blocks new registrations and leaves
   existing registrations and evidence intact.
9. The migration upgrades and downgrades cleanly, the models match the
   schema, and the existing PostgreSQL suites stay green.
10. Public and participant schemas still carry no admin-only fields, and no
    response includes another participant's evidence.
11. Draft mode (§9.9.3): a `draft-` version is accepted when `ENVIRONMENT` is
    explicitly `development` or `test`. Startup is refused for `staging`,
    `production`, an absent `ENVIRONMENT` (the default doesn't count), an
    empty value and an unrecognized value. The prefix match is
    case-sensitive: `Draft-…` is an ordinary identifier.
12. **Release and deployment check** (an operational check, not an
    automated test of the application). Before any production deployment
    and before any draft-mode deployment, confirm:
    - no draft-mode deployment can reach the production database: separate
      database, with production credentials and permissions not provided to
      it;
    - the production database contains no acknowledgement rows recorded
      against a `draft-` identifier.

**Out of scope for the contract and its implementation slice:** the wording
text, the frontend acknowledgement form, Slice D (the event-registration
destination), the public Register CTA switch, D-18 return-intent resumption,
Terms/Privacy pages, FQ-20, the email vendor and hosting.

#### 9.9.9 Draft wording (development draft)

> **Status: DRAFT. Not legally reviewed. No policy version. Not published.**
> This is the current development draft of the participant-facing text,
> consolidated in [Issue #106](https://github.com/Roshan-Baghwar/wolvstreet/issues/106)
> (2026-10-10) from the agreed drafting brief. It includes the Architecture
> Council's S4 and S5 edits, adopted by Roshan.
> - It is **not** approved policy text and **not** legal advice.
> - Legal review and Roshan's final approval are required before live
>   deployment enables registration with it.
> - It isn't the account-level Terms of Service or Privacy consent (§9.9.1).
> - It isn't yet the immutable, version-keyed frontend content of §9.9.3. It
>   becomes that only once it is approved under a newly chosen, non-`draft-`
>   version identifier. Until then, editing it spends no version.
> - Development and test may exercise it under a `draft-` identifier (§9.9.3,
>   draft mode). Evidence recorded that way is never approved-policy
>   evidence.

**Body** (displayed beside an unchecked checkbox at registration for a
covered event):

> **Before you register**
>
> **[S1]** This applies to this free, online WOLVS Academy event. Taking part
> requires no purchase, payment or deposit.
>
> **[S2]** The event is educational. It doesn't give trade signals or
> recommendations, or instructions to make any trade. **[S3]** WOLVSTREET
> doesn't manage, execute or facilitate trades or accounts for participants
> through the event.
>
> **[S4]** You decide independently whether to trade and what actions to
> take. WOLVSTREET does not make those personal trading decisions for you.
>
> **[S5]** Trading involves risk, and leveraged or derivative products can
> result in losses. Taking part in this educational event does not establish
> that trading is suitable for you.
>
> **[S6]** No returns, income, trading success or other financial outcome is
> promised. **[S7]** Attending doesn't give a certificate, credential or
> eligibility for any other WOLVSTREET programme.
>
> **[S8]** Please engage respectfully. Don't harass or disrupt others, and
> don't use the event or your access to it to solicit, spam or promote
> unrelated products or services. **[S9]** WOLVSTREET may cancel your
> registration or remove your access for material disruption, harassment,
> solicitation or spam, or another material breach of these expectations.
>
> **[S10]** Events and sessions may be rescheduled or cancelled.

**Checkbox label** (unchecked by default):

> I have read and acknowledge the participation expectations and risk
> information above.

**Where each sentence comes from:**

| Sentence | Basis |
|---|---|
| S1 | The covered event is free and online only (§9.9.2; PA §3.2; P1, §9.8) |
| S2, S3 | Educational; no signals or recommendations; WOLVSTREET doesn't direct, manage, execute or facilitate trades through the event (PA §41.1, §41.4, §41.7–8; §2.2, P9, BR-37) |
| S4 | The participant decides independently. This is product positioning, not a liability allocation or waiver |
| S5 | Risk disclosure for leveraged and derivative topics (PA §4.2) |
| S6, S7 | No promised outcome (PA §41.2); no credential or eligibility (BR-32, BR-35, P7) |
| S8, S9 | Narrow conduct baseline and proportionate removal, with no enforcement process promised (§9.7) |
| S10 | Rescheduling and cancellation (§7.3, §8.4) |

**Deliberately absent:**
- recording or privacy statements;
- reminders or confirmations (OQ-5);
- age or eligibility;
- liability or waiver language;
- legal-compliance claims;
- claims about other WOLVSTREET offerings;
- translations.

**Open for legal review before live deployment** (an unresolved release
check; no conclusion is asserted):
1. Whether the S5 disclosure is sufficient, including any India-specific or
   product-specific wording.
2. The S4 phrasing.
3. Age and eligibility requirements for these topics.
4. "Acknowledge" versus "agree" in the checkbox label.
5. The S9 removal wording.
6. The scope of the S2 "no recommendations or instructions" statement.
7. Any reference to the Terms of Service and Privacy Policy, once they are
   published (Layer 1 C-21).

**Product-owner review items (Architecture Council, Issue #106,
2026-10-12).** Recorded for Roshan's drafting. None is approved wording, and
none changes the draft above, its status or any configured version.
- **Boundaries for the final text** (Council recommendation):
  - the shared `academy_participation` policy stays narrow: online-only
    events whose requirements and risks genuinely fit it (§9.9.2); a
    materially different event stays uncovered rather than stretching the
    shared wording;
  - it is a participation and risk acknowledgement for one registration:
    distinct from the account-level Terms/Privacy consent, not a signature,
    and implying no fee or subscription;
  - no statement that sessions are or aren't recorded, and no blanket
    permission to record (already "deliberately absent" above);
  - no age threshold, no age collection or gating under OQ-4, and no
    statement that minors are eligible; age and eligibility stay a separate
    legal question before launch (legal item 3 above).
- **Candidate statements, for Roshan to decide whether and how to include**
  (both documented product facts; legal review applies):
  1. WOLVSTREET is not a broker, prop firm or custodian of participant funds
     (S3 is the nearest current sentence).
  2. Registration is not attendance, and waitlist promotion is not
     guaranteed (§10.1, §9.5, BR-24).
- **S8–S9 (conduct and removal) need explicit product review.** Their
  appearance in the drafting brief does not approve them. Before they are
  published, each expectation and each consequence must rest on an existing
  authoritative WOLVSTREET policy or an explicitly approved operational rule,
  with established grounds and decision authority, and WOLVSTREET must be able
  to administer it consistently. Otherwise it is left out of OQ-4 and decided
  separately.
- **Order:** legal review and Roshan's approval, then a frontend that knows
  the exact version, then the backend version is published (§9.9.3).

---

## 10. Attendance Model

### 10.1 Definition and level

**Attendance** records whether a registered participant attended a specific
session. It is recorded **per session, per registration**. **[v2 §6; assumption on level]**
Event-level participation is **derived** from session attendance, never stored
separately.

Being registered does not mean attending; the absence of an attendance record
means "not recorded", not "absent". **[v2 §6, P5]**

### 10.2 Attributes (conceptual)

| Attribute | Rule |
|---|---|
| `id` | UUID |
| `session_id` | Required |
| `registration_id` | Required; must belong to the session's event |
| `status` | `ATTENDED` \| `PARTIAL` \| `ABSENT` |
| `recorded_by` | `UserAccount.id` of the operator |
| `recorded_at`, `updated_at` | Server |
| `method` | `MANUAL` in V1 (reserved for future `IMPORTED` from a video platform or `CHECK_IN`) |
| `notes` | Optional internal note, ≤ 500 chars, admin-only |

Unique: one attendance record per **(session, registration)** (DB constraint).
Recording again updates the record (correction), audited. **[assumption]**
Each correction that changes `status`, `method` or `notes` appends one
immutable `academy_session_attendance_audit` row: the record, the actor
(`UserAccount.id`), the time, the action (`CORRECTED`) and the three values
before and after. The first recording is not audited — the record's own
`recorded_by`/`recorded_at` keep it, and the first correction's "before"
values preserve what was first recorded; re-recording identical values is not
a correction and adds no row. **[repo, Phase 3 Task 07]**

### 10.3 Status semantics

| Status | Meaning |
|---|---|
| `ATTENDED` | Attended the session substantially (online or physical). |
| `PARTIAL` | Joined late / left early / attended a meaningful part only. |
| `ABSENT` | Registered (confirmed) but did not attend. |

`EXCUSED` and `LATE` (present in the legacy `AttendanceStatus`) are **not**
carried forward: for free, optional events "excused" has no consequence, and
"late" is captured by `PARTIAL`. **[assumption]** — see OQ-7.

### 10.4 Attendance rules

- Only `CONFIRMED` registrations can have attendance recorded. **[assumption]**
  A walk-in at a physical event is first registered by staff (source `ADMIN`),
  then marked attended.
  > **Unresolved contradiction (Issue #144).** Staff registration conflicts
  > with §9.9.6: there is no admin bypass of the participant's acknowledgement,
  > and admin-add returns `409 academy_participant_acknowledgement_required`.
  > Walk-in registration is outside the initial scope, and no bypass is
  > proposed; the rule above is unchanged until it is resolved separately.
- Attendance cannot be recorded for a `CANCELLED` session or before a session's `starts_at`.
- A registration cancelled after attendance was recorded keeps that attendance history.
- Online and physical attendance use the same record; `method` distinguishes
  capture mechanisms in future. Automatic capture from Zoom/Meet/etc. is FUTURE.
- Bulk recording (mark all present, then adjust) is an admin UX convenience,
  not a separate concept.

### 10.5 Derived participation

For display and reporting only:

- **Attended an event**: at least one `ATTENDED` or `PARTIAL` session.
- **Completed an event**: event is `COMPLETED` and the participant met the
  completion threshold. The threshold is **OQ-6**; recommended default:
  attended (ATTENDED or PARTIAL) **all non-cancelled sessions** for
  single/weekend events, and a stated fraction for intensives.
- Completion confers **no certificate, credential, or Lab entitlement** in V1. **[v2 §41.6; P7]**

---

## 11. Resource Model

### 11.1 Definition

A **Resource** is educational material associated with Academy events:
reading material, presentations, recordings, worksheets, exercises, reference
material, downloadable documents. **[v2 §6]**

### 11.2 Ownership

A resource **belongs to exactly one event** and may optionally be **scoped to
one session of that event**. **[assumption]**

- `event_id` required; `session_id` nullable; when set, the session must belong
  to the same event (DB-enforced via composite FK or service check).
- Event-level resource: pre-reading, programme overview.
- Session-level resource: that session's slides, worksheet, recording.

A general many-to-many association table is **not** introduced: reusing one
file across events is done by creating a second resource row pointing to the
same URL/object. **[assumption]** This avoids a content-library abstraction V1 does not need.

A standalone public content library (v2 "Self-Paced Academy Foundations",
articles, research) is **not** modelled as event resources — see §25 and OQ-9.

### 11.3 Attributes (conceptual)

| Attribute | Rule |
|---|---|
| `id` | UUID |
| `event_id` | Required |
| `session_id` | Optional |
| `title` | Required |
| `description` | Optional |
| `resource_type` | `DOCUMENT` \| `PRESENTATION` \| `RECORDING` \| `WORKSHEET` \| `EXERCISE` \| `REFERENCE` \| `LINK` |
| `visibility` | `PUBLIC` \| `REGISTRANTS` |
| `location_kind` | `EXTERNAL_URL` (V1) \| `STORED_FILE` (see OQ-11) |
| `url` / `storage_key` | One of, matching `location_kind` |
| `sort_order` | Display ordering |
| `status` | `DRAFT` \| `PUBLISHED` \| `ARCHIVED` (hidden but retained) |
| `created_by`, `created_at`, `updated_at` | Server |

### 11.4 Visibility rules

| Resource visibility | Public visitor | Authenticated non-registrant | CONFIRMED registrant | WAITLISTED/CANCELLED registrant | Admin |
|---|---|---|---|---|---|
| `PUBLIC` (published, event published/completed/cancelled) | ✔ | ✔ | ✔ | ✔ | ✔ |
| `REGISTRANTS` | ✘ | ✘ | ✔ | ✘ | ✔ |
| `DRAFT` / `ARCHIVED` | ✘ | ✘ | ✘ | ✘ | ✔ |

- A registrant whose registration was `CONFIRMED` and who then cancelled after
  the event completed: **OQ-12** (recommended: registrants who attended keep
  access to `REGISTRANTS` resources of events they attended).
- Resources of a `DRAFT` event are never public.
- Recordings are **links to an established video host** in V1; Academy does not
  host or stream video. **[v2 §44; assumption]**

---

## 12. Participant Model

### 12.1 Who is an Academy participant

An **Academy participant** is a person with a canonical `UserAccount` who has
an **Academy participant record** — an Academy-owned record meaning "this
identity participates in WOLVS Academy". **[repo direction: identity-product-participant-boundary.md "Future direction" §2]**

- Created **implicitly on the user's first registration** (or explicitly by
  staff when registering someone). No separate "join Academy" step or approval. **[assumption]**
- Never created merely because a `UserAccount` exists, a role is granted, a
  Lead is submitted, or a Lab/Floor relationship exists. **[repo; P6, P7]**
- One participant record per identity: **unique `user_id`**. **[assumption]**

### 12.2 Why a new Academy-owned record, not `Student`

`Student` is the legacy Academy participant anchor of the **paid-programme**
model. **[repo]** It carries its own `email` (unique) and required `phone`,
duplicating identity data, and it anchors `Enrollment`, consent, payment,
Academy term and legacy evaluation history — and, today, Lab enrollments too.
Using it as the v2 participant would:

1. keep duplicating identity fields that `UserAccount` owns;
2. entangle new free-event data with paid-course, consent and Lab history;
3. force a required `phone` on every free registrant.

Therefore **[assumption, consistent with the committed future direction]**:

- **v2 Academy participation = a new Academy-owned participant record keyed by `user_id`.**
- **`Student` is retired completely** (Clean-Slate Decisions D4). It is not a
  historical anchor, and the v2 participant has no link to it. `student.user_id`,
  the `academy_participants` reconciliation service and its CLI retire with it.
- The v2 Academy is not architecturally dependent on
  `Student → Enrollment → AcademyEnrollmentTerm`. Legacy rows are
  development/test data, and no v2 view or rule reads them.
- The exact participant schema is decided by the Academy domain-design task.

OQ-13 (§26) is resolved in favour of the new record by the clean-slate decisions.

### 12.3 Participant attributes (conceptual)

| Attribute | Rule |
|---|---|
| `id` | UUID (Academy-domain identifier used by registrations) |
| `user_id` | Required, unique, FK → `useraccount.id` |
| `status` | `ACTIVE` \| `SUSPENDED` (Academy-level restriction, e.g. conduct; distinct from `UserAccount.status`) |
| `suspended_reason`, `suspended_at`, `suspended_by` | When suspended |
| `joined_at` | First registration instant |
| `phone` | Optional; only if OQ-14 decides physical events need it |
| `created_at`, `updated_at` | Server |

**Not stored here**: name, email, password, roles, account status — read from
`UserAccount`. **[repo]** Marketing/communication preferences are OQ-5.

`SUSPENDED` participants cannot create or re-activate registrations; existing
registrations are unaffected unless staff cancel them. Whether `SUSPENDED` is
needed in V1 at all is a low-risk assumption; it gives operations a
domain-scoped lever without disabling the whole identity. **[assumption]**

### 12.4 Participant ↔ identity rules

- Name and email shown in Academy always come from the current `UserAccount`.
- A `DISABLED` `UserAccount` cannot authenticate, so cannot use any
  authenticated Academy function; its participant record and history remain. **[repo]**
- Ownership checks compare the caller's `UserAccount.id` to
  `participant.user_id` — never by email matching. **[repo]**
- Deleting or merging identities is out of scope (identity domain).

### 12.5 Hosts / instructors

A **host assignment** links an event (or a session) to a presenter:

| Attribute | Rule |
|---|---|
| `event_id` or `session_id` | One of |
| `user_id` | Optional FK → `useraccount.id` (internal host) |
| `display_name` | Required; for external guest speakers this is the only identity |
| `title_or_bio` | Optional short public line |
| `sort_order` | Display |

Host assignment is **display and operational metadata only in V1**: it grants
no permissions. Host-scoped operations (a mentor recording attendance for their
own session) are deferred — see §19 and OQ-15. **[assumption]**

---

## 13. Event Types

`event_type` is a **classification** used for discovery, filtering and
reporting. In V1 it drives **no behavioural difference**; all types share the
same lifecycle, registration, attendance and resource rules. **[assumption]**

| Type | Typical shape | Source |
|---|---|---|
| `OPEN_SESSION` | 1 session, 1–2 hours, typically online. E.g. "Understanding Market Structure". ~1–2 per week when capacity allows. | [v2 §4.2] |
| `WORKSHOP` | 1 (occasionally 2) session(s), more hands-on than an open session. | [v2 §4.1] |
| `WEEKEND_BOOTCAMP` | 2 days, typically 2–4 sessions. Online or occasionally physical. | [v2 §4.2] |
| `INTENSIVE_BOOTCAMP` | 5–7 days, multiple sessions, significantly deeper. | [v2 §4.2] |
| `OTHER_PROGRAMME` | Any other educational programme operations defines. | [v2 "potentially other programmes"; assumption] |

Typical shapes are guidance for the admin UI (e.g. a warning when an
`OPEN_SESSION` has more than one session), **not constraints**. **[assumption]**

Self-paced foundations, articles, research and videos are **not event types**
(§25, OQ-9).

---

## 14. Lifecycle States (summary)

| Entity | States | Terminal | Section |
|---|---|---|---|
| Event | `DRAFT`, `PUBLISHED`, `CANCELLED`, `COMPLETED` | CANCELLED, COMPLETED | §7.3 |
| Session | `SCHEDULED`, `COMPLETED`, `CANCELLED` | COMPLETED, CANCELLED | §8.3 |
| Registration | `CONFIRMED`, `WAITLISTED`, `CANCELLED` | none (re-activation allowed) | §9.4 |
| Attendance | `ATTENDED`, `PARTIAL`, `ABSENT` | n/a (correctable record) | §10.3 |
| Resource | `DRAFT`, `PUBLISHED`, `ARCHIVED` | none | §11.3 |
| Participant | `ACTIVE`, `SUSPENDED` | none | §12.3 |

All transitions are performed by services (not generic PATCH of `status`),
derive actor and time server-side, and are recorded in an Academy audit trail. **[repo pattern]**

---

## 15. Business Rules

Numbered for reference by the database/API design task and tests.

### Identity, participation and authorisation

- **BR-1** User identity comes only from `UserAccount`. Academy never stores its own password, email identity or roles. **[repo]**
- **BR-2** Identity ≠ Academy participation ≠ authorisation. No platform role implies Academy participation; Academy participation grants no platform role. **[repo]**
- **BR-3** Disabled users cannot use any authenticated Academy functionality (401 from the existing authentication dependency). **[repo]**
- **BR-4** An Academy participant record is created only by a registration (self-service or admin), never implicitly by account creation, role grant, lead, Lab or Floor activity. **[assumption]**
- **BR-5** At most one Academy participant record per `UserAccount` (unique `user_id`). **[assumption]**
- **BR-6** Ownership of participant-scoped data is decided by `participant.user_id == current_user.id`; other participants' records return 404 (no existence disclosure). **[repo]**

### Free and open

- **BR-7** Academy V1 participation is free: no product, price, fee snapshot, billing order, payment, subscription, refund or gateway interaction. **[v2 §3.2]**
- **BR-8** Public event listings, event details, and `PUBLIC` resources require no authentication. **[v2 §3.2]**
- **BR-9** Online join details and `REGISTRANTS` resources are visible only to `CONFIRMED` registrants of that event and to admins. **[assumption]**

### Events and sessions

- **BR-10** Only `PUBLISHED` events are publicly visible as open; `DRAFT` events are invisible to non-admins. **[assumption]**
- **BR-11** An event cannot be published without at least one `SCHEDULED` session. **[assumption]**
- **BR-12** The v2 Academy participant has no dependency on, link to, or copy of legacy `Student` data; `Student` is retired (Clean-Slate D4). *(Amended in Task 09; originally: legacy history resolved through `Student.user_id`.)*
- **BR-13** `CANCELLED` and `COMPLETED` events accept no ordinary new registrations or re-activations. **[task brief; assumption]**
- **BR-14** Cancelling an event cancels its `SCHEDULED` sessions atomically and retains all registration and attendance history. **[assumption]**
- **BR-15** An event can be `COMPLETED` only when none of its sessions is `SCHEDULED`. **[assumption]**
- **BR-16** A session belongs to exactly one event for its whole life; `ends_at > starts_at`. **[assumption]**
- **BR-17** A session with recorded attendance cannot be rescheduled. **[assumption]**
- **BR-18** Session times are stored as UTC instants with an IANA display timezone. **[assumption; consistent with admission appointments]**

### Registration

- **BR-19** Registration is event-level; one registration row per (event, participant). **[assumption]**
- **BR-20** Registration requires a `PUBLISHED` event inside its registration window. Default window: publication → start of first scheduled session. **[assumption]**
- **BR-21** Confirmed registrations never exceed capacity; capacity is checked under an event row lock. **[assumption]**
- **BR-22** Duplicate registration requests are idempotent (§9.6). **[assumption]**
- **BR-23** A full event without a waitlist refuses registration with a stable reason code; with a waitlist it creates `WAITLISTED`. **[assumption]**
- **BR-24** Waitlist promotion is an explicit admin action in V1; never automatic. **[assumption]**
- **BR-25** Capacity cannot be reduced below the current confirmed count. **[assumption]**
- **BR-26** Registrations are never hard-deleted. **[assumption]**
- **BR-27** A `SUSPENDED` participant cannot create or re-activate registrations. **[assumption]**
- **BR-27a** Registration requires an event covered by a participation policy and the participant's own acknowledgement of its currently published version, recorded append-only against the registration. No administrator can acknowledge for a participant (§9.9). **[decided, OQ-4; implemented]**

### Attendance

- **BR-28** Registration does not equal attendance; attendance is a separate per-session record. **[v2 §6]**
- **BR-29** Attendance can be recorded only for `CONFIRMED` registrations, for non-cancelled sessions, after `starts_at`. **[assumption]**
- **BR-30** One attendance record per (session, registration); corrections update it with an audit entry (§10.2). **[assumption; implemented Phase 3 Task 07]**
- **BR-31** Event-level attendance and completion are derived, never stored as independent truth. **[assumption]**
- **BR-32** Attendance/completion confers no certificate, credential, Lab eligibility or entitlement. **[v2 §7, §41]**

### Resources

- **BR-33** A resource belongs to one event and optionally one session of the same event. **[assumption]**
- **BR-34** Academy does not host or stream video in V1; recordings are external links. **[v2 §44; assumption]**

### Boundaries

- **BR-35** Academy participation, registration, attendance or completion never creates, modifies, or is required for Lab membership, Floor membership, or any other product relationship. **[v2 §7, §28]**
- **BR-36** Academy V1 must not write to legacy `Enrollment`, `AcademyEnrollmentTerm`, `BillingOrder`, `Payment`, `LegalConsent`, `Cohort`, `AcademySession` or `Attendance` tables. **[assumption]**
- **BR-37** Academy content must not provide trade signals or directional calls; it is educational. **[v2 §41]** (editorial rule, not system-enforced)

---

## 16. Member Experience (authenticated)

"My Academy" is a small, professional workspace — **not** an LMS portal, and
not a dashboard of streaks or scores. **[v2 §41.5, §49]**

| Area | What the participant sees / does | Notes |
|---|---|---|
| Overview | Next upcoming session(s) with date/time in their timezone, join button when available, active registrations | Join button only for CONFIRMED and online/hybrid sessions |
| My events | Upcoming / past / cancelled registrations; registration status (Confirmed, Waitlisted, Cancelled); event status (e.g. "Event cancelled") | |
| Event view | Session schedule, delivery details, hosts, own attendance per session, `REGISTRANTS` + `PUBLIC` resources | |
| Actions | Register, cancel registration, re-register | Subject to BR-13, BR-20–27 |
| History | Events attended, sessions attended (ATTENDED/PARTIAL/ABSENT), derived completion | No certificates, scores, badges |
| Profile | Academy-owned fields only (§12.3); identity fields displayed read-only from `UserAccount` | Changing name/email/password is identity-domain functionality |

Out of scope for V1 member experience: progress percentages across a
curriculum, quizzes, assessments, discussion forums, messaging, recommendations,
certificates, and anything Lab-specific. **[v2 §45]**

---

## 17. Public Experience

| Page | Content | Authentication |
|---|---|---|
| Academy landing | What Academy is (free, open, digital-first), content pillars (Market Education, Risk, Research, Process, Professional Development **[v2 §51]**), upcoming events, neutral link to learn about Lab | None |
| Events listing | Upcoming published events: title, type, delivery mode, date range, host(s), capacity state | None |
| Event detail | Description, sessions (times in visitor's/local timezone with event timezone shown), delivery mode, venue (physical), hosts, capacity state, public resources, Register CTA | None to view; account to register |
| Past events | Completed events and their public resources/recordings (optional in V1) | None |
| Registration | Confirmation of registration status; what happens next | Account (OQ-1) |

Public copy must be consistent with v2: no fees, no "three-month programme",
no funded-account/evaluation positioning, no guarantees. **[v2 §2, §41]** The
current public Academy page contradicts this (§22.6); updating it is a
separate frontend task.

Public APIs must expose **only** public fields: never `join_url`, attendee
lists, registrant counts beyond a capacity state, internal notes, or
`REGISTRANTS` resources. **[assumption; security philosophy]**

---

## 18. Admin Experience

Target: delivered as admin screens on the C3 frontend over the existing
authentication (`get_current_admin`), with no separate admin system.
**Current state (updated 2026-10-11):** the legacy admin console was
removed in the September 2026 frontend reset. A V2 Academy admin console is
built (Issue #106 Milestones B-1 to B-3, frontend only).
- **What it does:** creates, edits and publishes events, operates their
  sessions, cancels and completes events, and shows each event's
  registrations read-only.
- **What it leaves to the ADMIN-only API under `/academy/admin`:**
  registration actions (cancel, promote), attendance, resources and
  reports. For a staff-controlled pilot, those may use a documented,
  access-controlled, auditable operator procedure, preferably a small tested
  script (§9.9.6).

Issue #144 (2026-10-14) chose admin screens, not an operator script, for
attendance, registration cancel and promote, and resources (Gate F,
milestone A-2). Reports and the participant directory are deferred.

### 18.1 Events

- Create event (DRAFT), edit per §7.4, delete DRAFT never-published events.
- Publish / unpublish (unpublish only with no registrations).
- Cancel event (reason required) — cascades to scheduled sessions (BR-14).
- Complete event (BR-15).
- Configure capacity, waitlist, registration window, delivery mode, timezone, hosts, tags.
- Set or clear the event's participation policy coverage (§9.9.2). **[decided; implemented in the API]**

### 18.2 Sessions

- Add / edit / reorder sessions; reschedule `SCHEDULED` sessions (BR-17).
- Complete / cancel sessions (reason on cancel).
- Manage delivery details (venue, join URL, instructions).

### 18.3 Registrations

- View registrations per event with filters (Confirmed / Waitlisted / Cancelled).
- Register a user on their behalf (source ADMIN) — requires an existing `UserAccount` (OQ-1). *Unavailable in V1 under the OQ-4 contract (§9.9.6): the API refuses it with `409 academy_participant_acknowledgement_required`.*
- Promote waitlisted → confirmed (capacity permitting), FIFO order suggested.
- Cancel/remove a registration (reason required).
- Export roster (CSV) for physical check-in. **[assumption]**

### 18.4 Participants

- Participant directory: name/email (from identity), joined date, registrations count, attendance summary.
- Participant detail: registrations, attendance history, identity link (no legacy `Student` link; `Student` is retired).
- Suspend / reinstate Academy participation (reason required).

### 18.5 Attendance

- Session roster of CONFIRMED registrants; mark ATTENDED / PARTIAL / ABSENT;
  bulk mark then adjust; correct later with audit.

### 18.6 Resources

- Add/edit/reorder resources at event or session level; set visibility and
  status; external URL in V1 (stored files per OQ-11).

### 18.7 Basic reporting

Derived from operational data, no analytics warehouse **[v2 §55]**:

- Per event: confirmed / waitlisted / cancelled counts, capacity utilisation,
  per-session attendance rate, attendance-to-registration ratio.
- Across events (date range): unique participants, new vs. returning
  participants, events run by type and delivery mode, total session attendance.
- No revenue, conversion-to-Lab, or financial metrics in Academy reporting. **[P1, P7]**

The per-event counts are implemented as admin-only read services and
endpoints: registration counts with remaining capacity (none for unlimited
capacity), and per-session ATTENDED / PARTIAL / ABSENT / not-recorded counts
over the event's `CONFIRMED` registrations. Rates are left to the client;
cross-event reporting is not yet implemented. **[repo, Phase 3 Task 08]**

### 18.8 Admin UI reuse

*(Historical: the shell, pages and design system described here were removed
in the September 2026 frontend reset. Future admin screens are built on the C3
foundation.)* The existing admin shell, layout, sidebar, design system
([admin-ui-design-system.md](archive/admin-ui-design-system.md)), auth context and
API client are reused. The existing Cohorts / Sessions / Attendance /
Enrollments / Students pages serve the legacy model and are classified in §23.

---

## 19. Authorisation Boundaries

Follows the committed layering **authentication → platform role → domain
participation → resource rules** ([authorization-boundaries.md](authorization-boundaries.md)). **[repo]**

| Capability | Dependency (existing or to add in the Academy access module) | Failure |
|---|---|---|
| View published events, event detail, PUBLIC resources | none (public) | — |
| Register / cancel own registration | `get_current_user` (ACTIVE account) → Academy service creates/loads participant | 401 unauthenticated/disabled; 409 business rule |
| View own registrations, attendance, REGISTRANTS resources, join details | `get_current_user` → resolve caller's Academy participant → registration ownership check | 401; 404 for records not owned; 403/404 if not a participant (see note) |
| All operational/admin actions | `get_current_admin` | 401; 403 |
| Host-scoped operations (own session roster/attendance) | **Deferred** (OQ-15) | — |

Notes:

- The Academy access module is `app/core/academy_access.py`. **[repo]** Today
  `require_academy_participant` resolves the **legacy `Student`**. Under the
  clean-slate decisions that resolution **retires**. The module is rebuilt over
  the v2 participant record, and the Task 04 participant tests that pin `Student`
  are replaced by v2 equivalents. No legacy dependency is kept alongside it.
  **[implementation dependency §27]**
- Registration endpoints must **not** use a "require participant" guard, because
  the first registration creates the participant.
- **Operations are ADMIN-only in V1**, matching every current operational route. **[repo]**
  Whether STAFF should run Academy operations is OQ-16; if yes, routes move
  deliberately to `require_any_role(STAFF, ADMIN)` route by route, as already
  recorded as Task 04 debt.
- MENTOR grants nothing in Academy by itself. **[repo]**
- No generic `ProductMembership` or `require_product_membership()` is
  introduced. **[repo]**
- No policy engine, permission tables, or ABAC. **[repo]**

---

## 20. Academy ↔ Lab Boundary

**Academy — Learn. Lab — Develop.** **[v2 §38]**

| Rule | Detail |
|---|---|
| No automatic membership | Academy registration, attendance or completion never creates or changes a Lab member record, enrollment, billing order, consent or entitlement. (BR-35) |
| No prerequisite | Lab must not require an Academy participant record, a legacy `Student`, an Academy registration, attendance, or completion. **[v2 §7, §28]** |
| No hidden chain | The forbidden shape is `UserAccount → Academy participant/Student → Lab`. The permitted shape is `UserAccount → Academy participant` and, independently, `UserAccount → Lab member`. |
| No shared participation table | No `ProductMembership`; each product owns its own participation record keyed by `user_id`. **[repo]** |
| Discovery only | Academy UI may contain neutral, informational links to Lab ("learn more about structured development"). No upsell gating, countdowns, scarcity or pressure. **[v2 §7, §40]** |
| Data access | Lab does not read Academy tables in V1. If a later product decision wants Lab to *display* a member's Academy history, it must go through an explicit Academy read service and a recorded decision; it must never become eligibility. **[assumption]** |

### Existing conflict (legacy, documented — not fixed here)

The current Lab implementation **does** depend on Academy:
`app/services/lab_eligibility.py` and `GET /students/{id}/lab-eligibility`
require an ACTIVE (current term) or COMPLETED Academy `Enrollment`, and Lab
enrollments themselves are `Enrollment` rows on a `Student`. This is recorded as
legacy behaviour in [identity-product-participant-boundary.md](identity-product-participant-boundary.md). **[repo]**

Consequences for Academy V1:

- The new Academy model must **not** feed that legacy rule: v2 registrations and
  attendance must never make someone "Lab eligible".
- Replacing Lab's eligibility policy is a **Lab** task (Lab Product
  Specification / Lab V1 membership), not an Academy task.
- The legacy Lab eligibility rule and the Academy enrollment data it reads are
  **retired together** in the clean-slate implementation (Clean-Slate D5, D6).
  No Academy data is kept intact for the Lab's sake.

---

## 21. Domain Ownership

### 21.1 Academy owns

- Academy participation (the Academy participant record and its Academy-level status)
- Educational events, their publication and lifecycle
- Sessions, schedules, delivery details
- Host assignments (as Academy metadata)
- Registrations and waitlists
- Session attendance
- Educational resources attached to events/sessions
- Academy reporting derived from the above
- Academy audit trail of its own state transitions

The legacy Academy tables (Student, Academy enrollments, terms, legacy
sessions/attendance, course-fee billing) are **not** owned as history. They
retire (§23).

### 21.2 Academy does NOT own

| Concern | Owner |
|---|---|
| Global identity, credentials, account status | Identity (`UserAccount`, `app/services/identity.py`) |
| Authentication, JWT | `app/core/security.py`, `app/core/deps.py` |
| Global authorisation / platform roles | `app/core/deps.py`, `UserRole` |
| Lab membership, onboarding, diagnostics, curriculum, journal, cohorts, feedback | Lab |
| Floor membership / environment | Floor (future) |
| Mind relationships | Mind (future) |
| Trading simulation, practice accounts, paper trading, market data | Future applied-practice / simulation domains |
| Brokerage, real-money trading, provider accounts, payouts | Nobody — explicitly not built **[v2 §41]** |
| WOLVS Intelligence | Intelligence (future) |
| Desk | Internal operation (future) |
| Public enquiries / CRM (`Lead`, admission appointments) | Shared platform/CRM concern, not Academy participation |
| Payments, billing, finance reporting | Finance/billing (Lab and legacy only; not Academy V1) |
| Legal consent document workflow | Consent/document system (shared). Academy V1 uses none: its OQ-4 participation acknowledgement is an Academy-owned registration record (§9.9), not a consent document |
| Physical sites / Financial Centres | Future facilities concept **[v2 §5, §29]** |

### 21.3 Dependency direction

```
Academy ──depends on──▶ Identity (UserAccount id, active status)
Academy ──depends on──▶ Auth dependencies (get_current_user, get_current_admin)
Lab     ──(must not)──▶ Academy
Academy ──(must not)──▶ Lab, Floor, Finance
Identity ─(must not)──▶ Academy   (already enforced by Task 04 import-boundary tests)
```

---

## 22. Existing Codebase Mapping

Inspected on `dev` at `54117bf`. The current Academy implementation is a
**paid, three-calendar-month, cohort-based programme**: a staff-created
`Student` is enrolled into an Academy `Product`, signs consent PDFs, pays a
full course fee through an `ACADEMY_COURSE_FEE` `BillingOrder` (manual or
Razorpay), is activated into an `AcademyEnrollmentTerm`, attends cohort
sessions, and is completed or withdrawn by staff. It is well built and heavily
tested — but it is the **legacy model** that v2 intentionally moves away from. **[v2 §6, §42–§43]**

### 22.1 Models

| Component | File | What it does today | Relation to v2 Academy |
|---|---|---|---|
| `UserAccount`, `UserRole` | `models/identity.py` | Canonical identity and platform roles | Foundation; Academy depends on it |
| `Student` | `models/academy.py` | Legacy Academy participant record; own unique email + required phone; nullable unique `user_id` → `UserAccount` | Legacy participant anchor; superseded by v2 participant record (§12.2) |
| `Cohort` | `models/academy.py` | Training batch (name, city, start/end date, capacity) | Closest legacy analogue to an Event; batch/term semantics do not fit open events |
| `Product` (type `ACADEMY`) | `models/product.py` | Catalog row with price, billing cycle, 3-month duration | Contradicts "Academy is free" |
| `Enrollment` | `models/enrollment.py` | Student × Product × optional Cohort, status PENDING/ACTIVE/COMPLETED/WITHDRAWN, fee snapshot; shared with Lab | Paid-course relationship; not a registration |
| `AcademyEnrollmentTerm`, `AcademyLifecycleEvent` | `models/academy_lifecycle.py` | Authoritative 3-month access term and append-only lifecycle log | Paid-term semantics; no v2 equivalent. Lifecycle-log *pattern* is reusable |
| `AcademySession` | `models/academy_operations.py` | Session belonging to a **Cohort**, local `date` + naive `time` (implicitly Asia/Kolkata), status SCHEDULED/COMPLETED/CANCELLED | Conceptually a session, but parented by cohort and timezone-naive |
| `Attendance` | `models/academy_operations.py` | Per (session, **enrollment**), PRESENT/ABSENT/LATE/EXCUSED | Conceptually attendance, but keyed to a paid enrollment |
| `BillingOrder` (`ACADEMY_COURSE_FEE`), `Payment` | `models/lab_membership.py`, `models/academy_flow.py` | Course-fee obligation and settlement | Contradicts "free" |
| `LegalConsent`, `ConsentTemplateVersion`, artifacts | `models/academy_flow.py` | Versioned signed-PDF consent per enrollment (Academy and Lab types) | Too heavy for free events; infrastructure stays for Lab |
| `Subscription` | `models/subscription.py` | Preserved legacy monthly history | Not Academy |
| Evaluation / Reward models | `models/academy_flow.py` | Retired legacy evaluation/reward history (archived) | Explicitly not Academy **[v2 §41.8]** |
| `Lead` | `models/lead.py` | Public enquiry (`interested_in` academy/lab/wolvs_floor) | CRM; still useful, but no longer the Academy entry path |
| `AdmissionAppointment` | `models/admission_appointment.py` | Admin-scheduled counselling appointment for a Lead | Admission counselling for a paid programme; not needed for free events |
| enums `EnrollmentStatus`, `AcademyTermSource`, `AcademySessionStatus`, `AttendanceStatus`, `ProductType.ACADEMY`, `BillingOrderPurpose.ACADEMY_COURSE_FEE` | `models/enums.py` | Legacy Academy vocabularies | New v2 enums needed (distinct names, §27) |

### 22.2 Services and core

| Component | What it does | Relation |
|---|---|---|
| `core/deps.py` | Authentication, `require_role`, `require_any_role`, `get_current_admin` | Reused as-is |
| `core/academy_access.py` | `require_academy_participant` (resolves legacy `Student` by `user_id`), `ensure_own_student` | Pattern reused; target record changes (§19) |
| `services/academy_participants.py` | Student ↔ identity resolution/reconciliation (Task 03) | Retires with `Student` (Clean-Slate D4) |
| `services/identity.py` | Account provisioning; system-wide identity acquisition (self-registration + email verification) for product workflows (OQ-1) | Dependency: account acquisition for public registrants (OQ-1) |
| `services/academy_lifecycle.py`, `enrollment_activation.py`, `enrollment_guards.py` | Term creation, activation, completion, withdrawal, guards | Paid-programme lifecycle |
| `services/academy_billing.py`, `course_payment.py` | Course-fee orders, settlement, reconciliation | Paid-programme billing |
| `services/academy_operations.py` | Session timing (hard-coded `Asia/Kolkata`), attendance-due logic | Legacy session operations |
| `services/lab_eligibility.py` | Lab eligibility **from Academy enrollment** | Lab-owned conflict (§20) |
| `core/product_operations.py` | Commercial operation policy: Academy = commercially active, one-time fee | Must not govern v2 Academy (no commercial operation) |
| Consent services (`consent_storage.py`, `document_security.py`, `pdf_security.py`, `malware_scanner.py`, …) | Private, scanned, checksummed document pipeline | Reusable infrastructure if stored-file resources are chosen (OQ-11) |

### 22.3 API routes (all operational routes are ADMIN-only today)

| Router | Academy-relevant endpoints | Relation |
|---|---|---|
| `students.py` | create/list/get Student; `GET /students/{id}/lab-eligibility` | Legacy participant admin; Lab coupling |
| `cohorts.py` | CRUD-lite cohorts, summaries | Legacy |
| `enrollments.py` | management list, create, get, readiness, status patch | Legacy (shared with Lab) |
| `academy_operations.py` | `/cohorts/{id}/sessions`, `/academy/sessions/{id}` (+status, roster, attendance), `/attendance/{id}`, `/students/{id}/attendance` | Legacy sessions/attendance |
| `academy_lifecycle.py` | lifecycle projection, withdraw, reconcile-term, admin reconcile | Legacy |
| `academy_billing.py` | course-fee orders, manual settlement, payment link, reconcile | Legacy |
| `consents.py` | consent templates, uploads, verification per enrollment | Shared (Academy legacy + Lab) |
| `payments.py`, `webhooks.py`, `gateway.py` | Generic payment + Razorpay webhook | Not Academy V1 |
| `leads.py` | public `POST /leads`; admin list/status/**convert to Student** | CRM kept; conversion is legacy Academy |
| `admission_appointments.py` | admin appointment scheduling for leads | CRM; not Academy V1 |
| `operations.py`, `admin.py` (dashboard) | summaries counting `AcademySession`, lifecycle counts, finance | Will need v2 Academy inputs later |
| `products.py` | catalog incl. Academy product | Academy product is legacy |
| `waitlist.py` | public in-memory email set (placeholder) | **Unrelated** to Academy event waitlists; must not be reused (in-memory, unauthenticated) |

There is **no** public (unauthenticated) Academy event or content API today;
the only public write paths are `POST /leads` and `POST /waitlist`. **[repo, authorization-boundaries.md route audit]**

### 22.4 Scripts

`bootstrap_database.py`, `seed_academy_demo.py`, `create_admin.py`,
`reconcile_academy_*`, `reconcile_student_identities.py`, and PostgreSQL
verifiers operate on the legacy model. The legacy-specific ones retire in the
clean-slate implementation. `bootstrap_database.py` and `create_admin.py` are
retained infrastructure (Legacy Retirement Inventory §9.3).

### 22.5 Tests (backend `tests/`)

Legacy Academy behaviour is pinned by, among others:
`test_academy_lifecycle.py`, `test_academy_operations.py`,
`test_academy_billing.py`, `test_enrollment_management.py`,
`test_consent_documents.py`, `test_dashboard_*`, `test_operations.py`,
`test_release_repairs.py`, `test_product_write_lockdown.py`,
`test_student_identity_boundary.py`, `test_authorization_boundaries.py`,
`test_leads.py`, `test_admission_appointments.py`, `test_lab_foundation.py`
(Academy-based Lab eligibility), and the PostgreSQL migration tests.
These are removed together with the legacy behaviour they pin, in the
clean-slate implementation. Retained infrastructure tests are re-pointed away
from legacy models and routes, and count-based route assertions are replaced by
behavioural guarantees (Clean-Slate D11). v2 Academy adds new test modules.

### 22.6 Frontend (`frontend/src`)

| Area | Files | Relation |
|---|---|---|
| Public Academy page | `pages/public/Academy.jsx`, `academyContent.js`, `publicConfig.js` meta | **Contradicts v2**: markets a paid "Three-month trader development" programme, Gold focus, funded-account evaluations, Lab as "funded trader preparation for Academy students and graduates" |
| Enquiry form | `pages/public/EnquiryForm.jsx` | "Enquire about Academy" → Lead; v2 primary action is register for a free event |
| Admin pages | `pages/admin/Students*`, `Cohorts*`, `Enrollments*`, `Sessions.jsx`, `SessionDetails.jsx`, `Attendance.jsx`, `Operations*`, `components/Students/*`, `components/Operations/*` | Legacy Academy operations |
| Admin shell | `components/Layout`, `components/Sidebar`, `auth/*`, `api/client.js`, admin design system | Reusable |

No participant-facing (non-admin) authenticated frontend exists yet.

### 22.7 Documentation

| Document | Status vs v2 |
|---|---|
| `academy-enrollment-lifecycle.md`, `academy-billing-finance.md`, `academy-v1-*` reports | Describe the legacy paid programme accurately; should be labelled legacy when the migration task lands |
| `wolvs-lab-foundation.md`, `wolvs-lab-membership-lifecycle.md` | Describe Academy-gated, payout-readiness Lab — superseded direction per v2; Lab spec task |
| `architecture/target-architecture.md` | **Stale**: describes a social trading network ("WOLVS"), Trade N Butter, and an older product set; conflicts with v2 |
| `backend-domain-reconciliation.md`, `product-write-path-policy.md` | Pre-v2 audit and current write-path policy; still accurate for legacy |
| `identity-*`, `authorization-boundaries.md` | Current and aligned with v2 |

This task does not edit those documents (scope); updates are listed as follow-ups (§28).

---

## 23. Keep / Modify / Replace / Retire / Future

> **Clean-slate amendment (Task 09).** This section originally classified legacy
> components as DEPRECATE ("stays temporarily for compatibility") and preserved
> legacy rows as history. Under the pre-production clean-slate decisions
> ([WOLVSTREET_PreProduction_Clean_Slate_Decisions.md](WOLVSTREET_PreProduction_Clean_Slate_Decisions.md),
> D1–D6), there is **no compatibility period and no historical preservation**
> for the legacy Academy model. Components previously marked DEPRECATE are now
> **RETIRE**: they are removed completely in the clean-slate implementation.
> Git history is the only historical record. The component-level retirement map
> is [WOLVSTREET_PreProduction_Legacy_Retirement_Inventory.md](archive/WOLVSTREET_PreProduction_Legacy_Retirement_Inventory.md).

Definitions:

- **KEEP**: valid as-is.
- **MODIFY**: survives with architectural change.
- **REPLACE**: superseded by a v2 concept; the legacy implementation is removed.
- **RETIRE**: obsolete; removed completely, with no v2 successor needed.
- **FUTURE**: valid later, not Academy V1.

Nothing is removed *by this specification*. Removal happens in the clean-slate
implementation tasks, and the migration lineage is reset to a fresh V2 baseline
(Clean-Slate Decisions D3).

### 23.1 Classification

| Component | Class | Rationale / destination |
|---|---|---|
| `UserAccount`, `UserRole`, `AccountStatus`, `IdentityRole` | **KEEP** | Canonical identity and roles; no Academy-specific roles added |
| `core/deps.py` auth/role dependencies | **KEEP** | Reused unchanged |
| Admin console shell, auth context, API client, admin design system | **KEEP** | v2 Academy admin lives inside it (after legacy navigation/content is removed) |
| Lifecycle/audit-log pattern (`AcademyLifecycleEvent` style: append-only, server actor/time) | **KEEP** (pattern only) | Reuse the pattern for v2 Academy audit; the table retires |
| Row-lock serialisation pattern | **KEEP** (pattern only) | Capacity enforcement (BR-21) |
| UTC instant + IANA display timezone convention | **KEEP** (pattern only) | Session times (BR-18) |
| `core/academy_access.py` | **REPLACE** | The domain-access *pattern* stays. The module is rebuilt over the v2 participant record; `Student` resolution retires |
| Admin dashboard / operations summaries (`admin.py`, `operations.py`) | **REPLACE** | Rebuilt from v2 events/sessions/attendance; legacy counts retire |
| `Lead` + public `POST /leads` | **MODIFY** (working decision) | Possible neutral CRM enquiry, fully detached from `Student`, Enrollment and `ProductType`; exact shape is open (Clean-Slate D7) |
| Public enquiry form (Academy variant) | **MODIFY** | Academy CTA becomes "browse / register for events" (frontend task) |
| Public Academy page + `academyContent.js` + `publicConfig.js` Academy meta | **REPLACE** | Paid 3-month / funded-evaluation positioning contradicts v2; replace with free, event-led Academy (frontend task) |
| `Cohort` | **REPLACE** → `Event` (for Academy use); table **RETIRE** | A multi-week programme becomes an Event with sessions. Lab cohorts are a separate, Lab-owned concept; `Cohort` is not reused for Lab |
| `AcademySession` | **REPLACE** → v2 Session; table **RETIRE** | Parent becomes Event; UTC instant + IANA tz; delivery details |
| `Attendance` (legacy table) | **REPLACE** → v2 session attendance; table **RETIRE** | Keyed to registration; statuses ATTENDED/PARTIAL/ABSENT |
| `Student` (and `student.user_id`, `academy_participants` service, `reconcile_student_identities` CLI) | **RETIRE** | Not a historical anchor (Clean-Slate D4). v2 participant keyed by `user_id` (§12.2) |
| `Enrollment` | **RETIRE** | Paid-course relationship; not a registration. The Lab use of it retires too (Lab spec §29) |
| `AcademyEnrollmentTerm`, `AcademyLifecycleEvent` | **RETIRE** | Paid-term access; no v2 equivalent |
| `Product` / `ProductType.ACADEMY` | **RETIRE** | Academy is free; there is no Academy catalog product in v2 |
| `BillingOrderPurpose.ACADEMY_COURSE_FEE`, `academy_billing` service/routes, Academy use of `Payment`, `course_payment.py` | **RETIRE** | No Academy charges in v2; no financial history to preserve (pre-production) |
| Academy consent document types (`ENROLLMENT_AGREEMENT`, `RISK_DISCLOSURE`, `PROGRAMME_POLICIES`) and the per-enrollment consent workflow | **RETIRE** | Disproportionate for free events. Lightweight terms acknowledgement is OQ-4. The document-security pipeline is a retirement candidate (Clean-Slate D9) |
| `academy_lifecycle`, `enrollment_activation`, `enrollment_guards` services & routes | **RETIRE** | Serve only the legacy paid programme |
| `students.py`, `cohorts.py`, `enrollments.py`, `academy_operations.py`, `academy_lifecycle.py`, `academy_billing.py` routes; `POST /leads/{id}/convert` | **RETIRE** | Legacy paid programme |
| Admin frontend Students / Cohorts / Enrollments / Sessions / Attendance / student workspace pages | **RETIRE** | v2 Academy admin screens (§18) are built fresh in a frontend task |
| `AdmissionAppointment` | **RETIRE** (candidate) | Counselling-before-admission belongs to the paid model; retained only if a V2 requirement asks for scheduling (Clean-Slate D8) |
| `core/product_operations.py` | **RETIRE** | Product-type write-path policy of the legacy model |
| `services/lab_eligibility.py`, `/students/{id}/lab-eligibility` | **RETIRE** (Lab-owned) | Academy-gated Lab eligibility conflicts with v2 (Lab spec §24) |
| Evaluation / Reward models, routes, archive | **RETIRE** | Not Academy **[v2 §41.8]** |
| `Subscription` | **RETIRE** | Not Academy |
| `waitlist.py` in-memory router | **RETIRE** | Unrelated placeholder; must not be mistaken for Academy event waitlists |
| Financial Centre / venue entity | **FUTURE** | V1 uses free-text venue **[v2 §5, §29]** |
| Session-level registration, session capacity | **FUTURE** | Only if programmes need pick-and-choose sessions |
| Automatic waitlist promotion, reminders, confirmation emails | **FUTURE** / OQ-5 | Needs notification infrastructure |
| Automated online attendance capture (video platform integration), QR check-in | **FUTURE** | `method` field reserved |
| Self-paced Foundations library, articles/research CMS | **FUTURE** / OQ-9 | Not an event; avoid building an LMS **[v2 §4.2, §44]** |
| Certificates, assessments, quizzes | **FUTURE** (if ever) | v2 warns against certificate/exam institute **[v2 §41.6]** |
| Host-scoped permissions (mentor records own session attendance) | **FUTURE** / OQ-15 | V1 is ADMIN-operated |
| Academy-level cohorts / community spaces | **FUTURE** | v2: "cohorts where relevant" (§43); not needed for V1 events |

### 23.2 Summary

| Class | Components |
|---|---|
| KEEP | Identity & roles, auth/role dependencies, admin shell, audit/row-lock/timezone patterns |
| MODIFY | `Lead`/enquiry flow (working decision) |
| REPLACE | `academy_access.py`, dashboard/operations summaries, public Academy page/content; `Cohort`→Event, `AcademySession`→Session, `Attendance`→session attendance (legacy tables retire) |
| RETIRE | `Student` (+ `user_id` link and reconciliation), `Enrollment`, `AcademyEnrollmentTerm`/lifecycle, Academy `Product`, Academy billing/payment, Academy consent workflow, legacy Academy routes/services/admin pages, admission appointments (candidate), product-operation policy, Academy-gated Lab eligibility, evaluation/reward, `Subscription`, in-memory waitlist |
| FUTURE | Venues/Financial Centres, session-level registration, notifications/automation, automated attendance, content library, certificates, host permissions, Academy cohorts/community |

---

## 24. V1 Scope

Academy V1 includes exactly:

1. Academy participant record keyed by `user_id`, created on first registration; Academy-level suspension.
2. Events: DRAFT/PUBLISHED/CANCELLED/COMPLETED, types (§13), delivery mode, capacity, waitlist flag, registration window, timezone, hosts, tags.
3. Sessions: one or more per event, UTC + IANA tz, delivery details, SCHEDULED/COMPLETED/CANCELLED, in-place reschedule.
4. Registrations: event-level, CONFIRMED/WAITLISTED/CANCELLED, capacity-safe, idempotent, participant cancel, admin add/promote/remove.
5. Attendance: per session per registration, ATTENDED/PARTIAL/ABSENT, manual recording with correction audit.
6. Resources: event- or session-scoped, PUBLIC/REGISTRANTS visibility, external URLs (stored files per OQ-11).
7. Public read APIs for published events, sessions (public fields) and public resources.
8. Authenticated participant APIs: register, cancel, my registrations, my attendance, registrant resources, join details.
9. Admin APIs and screens inside the existing console for all of the above plus basic reporting (§18.7).
10. Academy audit trail of state transitions.
11. Tests pinning the business rules (§15) and authorisation boundaries (§19), including Academy ↛ Lab.

### Initial-scope exit gates (Issue #144)

Issue #144 (2026-10-14) is the canonical record of these gates, their scope
and their acceptance criteria. This is a summary only.

- **Gate F, feature-complete for the initial scope**, verified end to end
  through the UI against the real API, with automated tests and green CI:
  - participant: a1 cancel own registration; a2 event view with schedule and
    join details; a3 registrant resources; a4 registrations and attendance
    history (milestone A-1);
  - admin: a5 attendance recording with correction audit; a6 registration
    cancel and waitlist promotion; a7 resource management (milestone A-2);
  - the `complete_session` guard (§8.3), milestone A-2.
- **Gate L, operational launch readiness**, separate from Gate F: production
  email delivery, published Terms and Privacy, approved and published OQ-4
  wording, deployment, secrets, worker operation, backup and restore, and the
  `dev` → `main` release review. Passing Gate F is not launch readiness.
- **Deferred from both gates:** hosts and tags, the participant directory,
  Academy-level participant suspension, cross-event reporting and summary
  screens, extra event-list and past-event pages, OQ-6 completion display, CSV
  export and roster pagination, the Academy profile, STAFF operations
  (OQ-16), notifications (OQ-5), auto-completion (OQ-10) and walk-in
  registration (§10.4).

---

## 25. Future Scope (explicitly not Academy V1)

- Full LMS / video-course engine, course progress tracking, quizzes, assessments.
- Self-paced Foundations library and articles/research CMS (OQ-9).
- Video hosting/streaming; automatic attendance from video platforms.
- Certificates or credentials; complex certification systems.
- Notifications (email/SMS/WhatsApp), reminders, calendar invites, automatic waitlist promotion (OQ-5).
- Session-level registration and session capacity.
- Approval/application-based registration (OQ-3).
- Paid Academy programmes or any payment infrastructure for Academy participation (OQ-2).
- Financial Centre / venue management.
- Community spaces, forums, messaging.
- AI tutor, recommendations, adaptive content.
- Gamification of any kind (XP, badges, streaks, leaderboards) — not planned. **[v2 §41.5]**
- Trading simulator, chart exercises, paper trading, market data, broker integration.
- Lab, Floor, Mind, Desk and Intelligence functionality.

---

## 26. Open Questions

### 26.1 Established by Product Architecture v2 (not open)

- Academy is free, open, digital-first, and the public educational layer. (§3.2, §4)
- Conceptual model: Events → Sessions → Registrations → Attendance → Resources → Participants. (§6)
- Event forms: open sessions (1–2 h, ~1–2/week), weekend bootcamps (2 days), intensive bootcamps (5–7 days), self-paced foundations. (§4.2)
- Physical delivery is occasional and happens at professional infrastructure, not a branch network. (§5)
- Academy is not a mandatory funnel; not every participant becomes a Lab member. (§7, §40)
- Academy must not become a coaching institute, certificate/exam system, LMS, or gamified platform. (§41)
- V1 excludes simulation, broker integration, market data, AI coaching, Intelligence, complex Floor. (§44–§45)

### 26.2 Reasonable implementation assumptions made by this spec

(Changeable in review without contradicting v2; tagged **[assumption]** inline.)

- New Academy participant record keyed by `user_id`; `Student` is retired (§12.2). This is now **settled** by Clean-Slate D4, and OQ-13 is resolved.
- Registration is event-level; one row per (event, participant); re-activation reuses the row.
- States: Event DRAFT/PUBLISHED/CANCELLED/COMPLETED; Session SCHEDULED/COMPLETED/CANCELLED; Registration CONFIRMED/WAITLISTED/CANCELLED; Attendance ATTENDED/PARTIAL/ABSENT.
- No PENDING/approval registration state; no EXCUSED/LATE attendance.
- Capacity is event-level, counts confirmed only; manual waitlist promotion.
- Default registration window: publication → first session start.
- Event cancellation does not rewrite registrations.
- Sessions rescheduled in place; blocked once attendance exists.
- Resources belong to one event, optionally one session; external URLs in V1.
- Operations are ADMIN-only in V1; hosts are metadata only.
- No new platform roles.

### 26.3 Genuinely unresolved product/business decisions

| ID | Question | Why it matters | Recommended default |
|---|---|---|---|
| **OQ-1** | **How does a public visitor obtain an account to register?** Accounts are invite-only today (no public signup). Options: (a) public self-signup in the identity domain; (b) guest registration by email with later account claim; (c) staff-created accounts only. | Blocks self-service registration. (b) creates duplicate-identity risk; (a) is an identity-domain feature (email verification, abuse controls). | (a) public self-signup delivered as a separate **identity** task before Academy self-service launch; Academy requires an account. **RESOLVED at the architectural/identity level:** public Academy registration requires a WOLVSTREET identity. Option (a) exists as a system-wide identity capability (`POST /auth/register` + email verification, [identity-and-authentication.md](identity-and-authentication.md)), used contextually from the registration flow rather than as a global site signup (Product Architecture v2 §48.1). Academy owns only the participant/registration created afterwards. Self-service launch is **not** production-ready until email delivery, resend verification and abuse/rate protection land. *(Status, Issue #98: resend verification and abuse/rate protection exist, and so does the frontend identity journey. Production email delivery (no vendor adapter) and the event-registration destination do not.)* |
| **OQ-2** | Will any Academy programme ever be paid (e.g. physical intensive bootcamps)? | v2 says "fundamentally free" but does not rule out cost recovery. | V1: all free. Any paid programme is a new explicit decision and a new billing design, not the legacy course-fee path. |
| **OQ-3** | Do some events (e.g. intensives) need application/selection instead of first-come registration? | Would add a PENDING state and review workflow. | V1: no; first-come with capacity + waitlist. |
| **OQ-4** | Must registrants acknowledge terms / risk disclosure / code of conduct at registration? If so, a click-through versioned acknowledgement, or nothing? | Legal/compliance; affects registration schema. The legacy signed-PDF consent flow is not proposed. | Click-through acknowledgement of a versioned public terms/risk page, recorded on the registration. Needs legal confirmation. **Direction (Issue #98, 2026-10-09; not a resolution):** an explicit, unticked, versioned acknowledgement of the event's participation requirements and relevant risk disclosure, recorded by the backend against the registration with its version and timestamp. It is separate from the account-level Terms and Privacy consent. Roshan, as product owner, drafts the wording, which is then reviewed. Approved wording is versioned, never silently replaced. **Contract AGREED (Issue #106, 2026-10-10), §9.9:** explicit event coverage (`participation_policy`, `NULL` = not registrable); participant-only acknowledgement with no admin bypass (admin-assisted registration unavailable in V1); append-only evidence per registration, new evidence on re-activation; no forced re-acknowledgement in V1; immutable version-keyed wording with frontend-first rollout. **Wording:** an unversioned development draft is in §9.9.9. It isn't legally reviewed; legal review and Roshan's final approval are required before live deployment. **Implemented end to end:** backend Slices A–C (registration requires and records the acknowledgement) and frontend Slices D-a and D-b (the Register action and the acknowledgement form). Production stays closed until a version is published. |
| **OQ-5** | Notifications: are confirmation emails, reminders, reschedule/cancellation notices required for V1 launch? Which channel and provider? Marketing consent? | No notification infrastructure exists; affects waitlist promotion and operations. | Required for a real launch but delivered as a separate platform notification task; Academy V1 core does not block on it. |
| **OQ-6** | Event "completion" threshold per event type (for history display)? | Display only; no credential. | All non-cancelled sessions attended (ATTENDED/PARTIAL); intensives configurable later. |
| **OQ-7** | Is `EXCUSED` (or `LATE`) attendance needed operationally? | Minor schema choice. | No. |
| **OQ-8** | Should "Postponed" be a visible event state? | Public communication during uncertainty. | No state; reschedule or cancel. |
| **OQ-9** | How are self-paced Foundations, articles, research and videos delivered — CMS/static content, or a backend content domain? | Risk of building an LMS; content pillars in v2 §51. | Static/editorial content outside the event domain for V1; a content domain is FUTURE. |
| **OQ-10** | Should sessions auto-complete after `ends_at` (reconciliation job) or stay manual? | Operational hygiene; the codebase uses operator-run reconciliation commands, no schedulers. | Manual in V1; optional dry-run/apply command later. |
| **OQ-11** | Resource files: external links only, or WOLVSTREET-hosted uploads (reusing the private storage/scanning pipeline)? | Storage provider, malware scanning and retention are unresolved production decisions already. | External URLs in V1. |
| **OQ-12** | Do registrants retain access to REGISTRANTS resources after cancelling / after the event? | Access semantics. | Attended participants keep access; others lose it on cancellation. |
| **OQ-13** | **Confirm the participant model**: new Academy participant record keyed by `user_id` (recommended) vs. evolving legacy `Student` into the v2 participant. | Most consequential modelling decision. | **RESOLVED (Task 09, Clean-Slate D4):** new record keyed by `user_id`; `Student` retired completely. The exact schema belongs to the domain-design task. |
| **OQ-14** | Is a phone number (or city) required for physical events? | Privacy/data minimisation vs. operations. | Optional Academy-owned field, collected only for physical/hybrid events if operations require it. |
| **OQ-15** | Should hosts/mentors manage their own sessions (roster, attendance, resources)? | Needs host-scoped authorisation in the Academy access module. | Not in V1. |
| **OQ-16** | Should STAFF (not only ADMIN) operate Academy? | Existing debt: every operational route is ADMIN-only. | Decide with the admin role split; V1 stays ADMIN. |
| **OQ-17** | **Legacy paid Academy cut-over**: does the paid three-month course (a) stop taking new students when v2 Academy launches, or (b) continue alongside free events as a separately named programme (possibly Lab-adjacent)? Are there live paying students/enrollments, and how are they honoured to completion? | Business, legal and customer-commitment decision; gates DEPRECATE→retire, the Lab spec, and the public copy/legal-content change (which needs compliance sign-off). Option (b) would still keep the paid course **outside** the free Academy event model (no fees on events). | **RESOLVED (Task 09, Clean-Slate D1/D5):** WOLVSTREET is pre-production, so there are no live paying students or enrollments to honour. The paid course is retired completely; there is no freeze or cut-over period. Public/legal copy replacement still needs product/legal sign-off (Lab LOQ-28). |
| **OQ-18** | Timezone and locale: Academy is India-first (IST) today. Are events expected across timezones? | Display defaults. | Store UTC + IANA tz per event/session; default `Asia/Kolkata`. |
| **OQ-19** | Should participants be able to see who else is registered (community) or host names only? | Privacy. | No attendee visibility in V1. |
| **OQ-20** | Data retention for registrations/attendance of free events. | Privacy/legal; retention is already an open platform decision. | Follow the platform retention decision when made. |

---

## 27. Implementation Dependencies

| # | Dependency | Owner | Blocks |
|---|---|---|---|
| D1 | ~~Decision on OQ-13 and OQ-17~~ — resolved by the Clean-Slate Decisions (Task 09) | — | — |
| D2 | Account acquisition for public registrants (OQ-1): identity capability **implemented**; email delivery, resend verification and abuse protection outstanding | Identity / platform tasks | Self-service registration launch (admin-registered flow can proceed) |
| D3 | Academy access module rebuilt over the v2 participant record in `app/core/academy_access.py`; legacy `Student` resolution and its tests retire (Clean-Slate D4, D11) | Academy domain/API task | Participant APIs |
| D4 | **Table/enum naming**: legacy tables `academysession` and `attendance` and enums `AcademySessionStatus`, `AttendanceStatus` already exist. v2 tables/enums need distinct names (e.g. `academy_event`, `academy_event_session`, `academy_registration`, `academy_session_attendance`, `academy_resource`, `academy_participant`) | Academy domain model task | Migrations |
| D5 | v2 Academy tables are created on the **fresh V2 migration baseline** (Clean-Slate D3), not as additive revisions on the legacy chain from `b8d3e6f1a2c5`. Legacy tables are dropped by the reset | Migration-baseline task, then Academy implementation task | Everything v2 |
| D6 | Timezone convention (UTC-naive persistence + IANA display tz, as admission appointments) applied to sessions | Academy domain model task | Sessions |
| D7 | Notification capability (OQ-5) | Platform task | Automatic promotion, reminders |
| D8 | Legal copy for registration acknowledgement (OQ-4). The contract is agreed (§9.9). A development draft of the wording is in §9.9.9; its legal review and final approval are pending | Legal/product | Implementing the §9.9 contract and publishing a policy version |
| D9 | Frontend: public Academy pages, participant "My Academy", admin Academy screens | Frontend tasks (Phase 2.4) | User-visible launch |
| D10 | Removal of the legacy Lab implementation, including Academy-based eligibility (Clean-Slate D6) | Clean-slate implementation task | Full removal of Academy→Lab legacy coupling |

---

## 28. Proposed Next Engineering Steps

Each is a separate, narrowly scoped task; none is started by this spec.

1. **Human/product review of this spec**, resolving at least OQ-1 and OQ-4 (OQ-13 and OQ-17 are resolved by the Clean-Slate Decisions). *(OQ-1 is resolved at the identity level. OQ-4's contract is agreed (§9.9). An unversioned development draft of the wording is in §9.9.9, and its legal review and final approval are pending.)*
2. **WOLVS Lab Product Specification** (v2 §58 step 3) — including Lab's own
   membership/eligibility independent of Academy, and the fate of the current
   Lab enrollment/billing/consent machinery.
3. **Academy V1 domain model & API design** — tables, constraints, indexes,
   enums (distinct names, D4), service boundaries, endpoint contracts, error
   reason codes, access-module changes (D3), audit trail shape.
4. ~~Legacy Academy migration & freeze strategy~~ — **superseded (Task 09)**.
   There is no freeze or honouring of legacy enrollments. The legacy Academy is
   removed by the clean-slate implementation and the migration lineage is reset
   to a fresh V2 baseline (Clean-Slate Decisions D1, D3, D5).
5. **Academy V1 backend implementation** — V2 migration(s) on the fresh baseline, models,
   services, public/participant/admin routes, tests for §15 rules and §19
   boundaries (including an explicit "Academy registration does not change Lab
   eligibility or membership" test).
6. **Identity: account acquisition for product workflows** (OQ-1). Registration and email verification are implemented; email delivery, resend verification and abuse protection remain.
7. **Frontend (Phase 2.4)** — replace the public Academy page, add "My Academy",
   add admin Academy screens. Legacy admin pages are removed by the clean-slate implementation.
8. **Documentation follow-ups** — mark `architecture/target-architecture.md` as
   superseded by v2; label Academy legacy docs; update Lab docs after the Lab spec.

---

*End of WOLVS Academy Product Specification (V1).*
