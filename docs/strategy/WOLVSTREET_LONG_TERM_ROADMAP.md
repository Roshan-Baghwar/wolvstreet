# WOLVSTREET — Long-Term Roadmap

> Status: Foundational
> Scope: Internal
> Last Updated: 2026-09-30
> Source of Truth: Yes — for the phase sequence and the gates between phases
> Maturity: Phase 0 Current · Phase 1 Near-term · Phase 2 Planned · Phase 3 Planned · Phases 4–5 Long-term · Phases 6–7 Exploratory

**Derives from:** [WOLVSTREET_VISION.md](../WOLVSTREET_VISION.md),
[WOLVSTREET_ARCHITECTURE.md](../WOLVSTREET_ARCHITECTURE.md),
[Global Strategy](WOLVSTREET_GLOBAL_STRATEGY.md).
**Detail for Desk and Intelligence:** [Desk Vision](../desk/WOLVSTREET_DESK_VISION.md),
[Intelligence Vision](../intelligence/WOLVS_INTELLIGENCE_VISION.md).

This document describes how WOLVSTREET's capabilities could evolve. It uses
**phases, not dates**. Phases are ordered by dependency, not by calendar, and
a phase starts when the previous phase's gate is met, not when a date arrives.

Rough horizons, for orientation only:

| Horizon | Phases most likely in view |
|---|---|
| ~1 year | Phase 0 → Phase 1, beginnings of Phase 2 |
| ~3 years | Phases 2–3 |
| ~5 years | Phases 3–5, if earlier phases succeed |
| 10+ years | Phases 6–7, if ever |

These are not predictions. Phases may take much longer, overlap, or never
happen.

---

## How to read each phase

Every phase lists:

- **Objective** — what the phase is for;
- **Capabilities** — what exists when it is done;
- **Dependencies** — what must already be true;
- **Possible milestones** — observable evidence of progress (not targets);
- **Must NOT be attempted prematurely** — the guardrails.

Product work within a phase still follows the engineering rule: product
architecture → domain architecture → technical architecture → implementation
(Product Architecture v2 §46).

---

## Phase 0 — Foundation

**Maturity: Current.**

**Objective:** a sound engineering and product foundation.

**Capabilities (in place):**

- FastAPI / SQLModel / PostgreSQL / Alembic backend as a modular monolith;
  fresh V2 migration baseline;
- unified identity, roles, authorisation boundaries, email verification,
  contextual account acquisition;
- Academy V1 backend: events, sessions, registrations, attendance and audit,
  resources, reporting, APIs;
- C3 public frontend foundation;
- product specifications for Academy and Lab;
- tests, lint, build and migration checks; `main` / `dev` / task-branch workflow;
- this foundational documentation set.

**Remaining to close the phase:** email delivery, resend verification,
abuse protection and password reset — prerequisites for any self-service
launch.

**Must NOT be attempted prematurely:** any Desk, Intelligence or Network
engineering.

---

## Phase 1 — Product Validation

**Maturity: Near-term.**

**Objective:** prove that people want WOLVSTREET's education and development
products, and that WOLVSTREET can operate them.

**Capabilities:**

- Academy public experience: event pages, registration, participant views,
  admin operations; the first free bootcamps and sessions actually run;
- approved public copy for Academy, Lab, Floor, Mind and Desk pages;
- the authenticated Portal (location to be decided);
- Lab V1: membership, onboarding, diagnostic, curriculum, practice,
  assignments, journal, calendar, cohorts, instructor feedback, development
  profile;
- a billing and payment model for Lab;
- Mind's initial model defined (practitioners, clinical boundary, legal review).

**Dependencies:** Phase 0 complete; Lab billing, admission and terms decisions;
instructor operating model; legal review of copy and terms.

**Possible milestones:**

- Academy events run with real participants, and people return;
- first Lab cohort operating;
- evidence from Lab that members' process measures improve over time;
- retention that indicates real value.

**Must NOT be attempted prematurely:** trading simulation engine, live market
data, broker integrations, AI coaching, physical Floor, any Intelligence
product, aggressive marketing or paid acquisition before the product works.

---

## Phase 2 — Research Infrastructure

**Maturity: Planned.**

**Objective:** build the data, simulation and research tooling that both Lab
applied practice and Desk research need.

**Capabilities:**

- market-data ingestion and a historical, point-in-time database;
- a reproducible research environment with versioned code and data;
- a backtesting engine with realistic cost modelling;
- the research log and strategy register (Desk Vision §4.1, §10);
- Lab V2 applied practice: chart exercises, historical scenarios, decision
  exercises; later, historical replay and simulation (Lab V3);
- analytics and dashboards (Intelligence 0).

**Dependencies:** Phase 1 revenue or funding to pay for data; data licences
that permit the intended uses; the decision on shared vs separate market-data
infrastructure (Architecture §9.3).

**Possible milestones:**

- research studies completed end-to-end and recorded, including failures;
- Lab members use historical decision exercises;
- data-quality checks running and catching real problems.

**Must NOT be attempted prematurely:** live trading; ML research before data
quality is established; building a charting platform (use established
charting); large vendor contracts before needs are known.

---

## Phase 3 — Desk 1.0

**Maturity: Planned.**

**Objective:** demonstrate that WOLVSTREET can build repeatable, testable
trading systems and operate them within limits, with small internal capital.

**Capabilities:**

- legal entity and brokerage structure for Desk;
- paper-trading engine on live data;
- a risk engine in the order path, with strategy, position, portfolio and firm
  limits, drawdown controls and kill switches;
- order management and broker connectivity (automated or semi-automated);
- live monitoring, attribution and reporting;
- one or a few simple systematic strategies that have passed the research
  lifecycle;
- Intelligence 1 (analytics and research tooling in real use).

**Dependencies:** Phase 2 research infrastructure; legal, regulatory and tax
advice; trading capital that WOLVSTREET can afford to lose; broker rules on
automated trading confirmed.

**Possible milestones:**

- strategies moved through paper trading into small deployment according to
  written criteria;
- live behaviour compared honestly with expectation;
- a period of operation with no uncontrolled limit breaches;
- post-mortems written for failures.

**Must NOT be attempted prematurely:** significant leverage; external capital;
illiquid or complex instruments before basics are proven; low-latency
trading; market making; publicising Desk results.

---

## Phase 4 — Quantitative Institution

**Maturity: Long-term.**

**Objective:** grow from a small systematic operation into a quantitative
research institution (Desk 2.0).

**Capabilities:**

- dedicated quantitative researchers and developers;
- multiple strategies and portfolio construction across them;
- institutional-quality datasets;
- systematic execution and transaction-cost analysis;
- ML research on mature data;
- formal separation of research, risk and operations;
- stronger infrastructure, security and redundancy.

**Dependencies:** a Desk 1.0 record of disciplined operation; capital for
people and data; a culture that attracts serious researchers.

**Possible milestones:** a multi-strategy portfolio operating within limits;
independent risk function; research throughput increasing.

**Must NOT be attempted prematurely:** scaling capital faster than evidence;
hiring faster than culture can absorb; Desk 3.0 activities.

---

## Phase 5 — Intelligence Platform

**Maturity: Long-term.**

**Objective:** WOLVS Intelligence becomes a serious internal technology
layer (Intelligence 2–3).

**Capabilities:**

- a common data foundation across research, risk, portfolio and monitoring;
- knowledge systems over WOLVSTREET's research history;
- AI-assisted research tooling with provenance and controls;
- integrated decision-support workflows;
- Lab process analytics built on Intelligence technology (on members' own
  data).

**Dependencies:** Phases 2–4 producing data, research history and demanding
users; engineering team.

**Possible milestones:** researchers measurably faster; decisions traceable
to evidence; internal adoption across the institution.

**Must NOT be attempted prematurely:** an external Intelligence product;
AI systems with any trading or allocation authority.

---

## Phase 6 — Advanced Financial Infrastructure

**Maturity: Exploratory.**

**Objective:** consider advanced capabilities that only a mature institution
could attempt.

**Possible capabilities:**

- Desk 3.0 directions: exchange connectivity, low-latency infrastructure,
  sophisticated pricing, market making, options, futures, FX, digital assets,
  cross-market strategies;
- institutional-grade trading and research infrastructure;
- an external Intelligence form (Intelligence 4), if justified;
- expansion beyond India.

**Dependencies:** Phases 4–5 established; substantial capital; specialised
talent; the required regulatory permissions.

**Must NOT be attempted prematurely:** any of the above before Desk 2.0 and
Intelligence 3 are proven. Market making and HFT are not goals in themselves.

---

## Phase 7 — Financial Network / WINR

**Maturity: Exploratory.**

**Objective:** answer a research question, not build a product:

> If programmable blockchains become a global financial layer, what
> infrastructure could WOLVSTREET build that provides value beyond existing
> general-purpose chains such as Solana, Sui and Aptos?

**Possible directions (all open):** programmable financial infrastructure,
settlement, digital assets, INR and global financial rails, WINR ("WOLVS in
Rupees") as one concept to evaluate. Earlier R&D questions — portable
financial identity, verifiable performance, programmable compliance — remain
open (see the superseded
[Long-Term Ecosystem Vision §7.2](../archive/WOLVSTREET_Long_Term_Ecosystem_Vision.md#72-layer-4--financial-network-questions)).

**Dependencies:** a credible answer to the research question; regulatory
clarity; deep technical and financial capability.

**Must NOT be attempted prematurely:** specifying a chain, token or protocol;
issuing any token or INR-linked instrument; public announcements;
blockchain dependencies in the product platform; positioning WOLVSTREET as a
crypto company.

---

## Cross-phase rules

1. A phase's gate is met by evidence, not by effort spent.
2. Earlier phases are never abandoned for later ones. Academy and Lab remain
   core even when Desk exists.
3. Long-term phases shape architecture only by keeping options open, never by
   adding current scope.
4. If a phase fails, the roadmap is revised in writing; the failure is
   recorded, not hidden.
5. This roadmap is reviewed at every phase transition.
