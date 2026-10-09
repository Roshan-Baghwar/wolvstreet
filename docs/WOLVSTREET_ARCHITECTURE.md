# WOLVSTREET — Architecture

> Status: Foundational
> Scope: Internal
> Last Updated: 2026-09-30
> Source of Truth: Yes — for the institution's layers, divisions, flows and boundaries
> Maturity: Mixed — labels as defined in [Vision §2](WOLVSTREET_VISION.md#2-maturity-labels)

**Derives from:** [WOLVSTREET_VISION.md](WOLVSTREET_VISION.md).
**Detailed by:** [Product Architecture v2](WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md),
[Global Strategy](strategy/WOLVSTREET_GLOBAL_STRATEGY.md),
[Desk Vision](desk/WOLVSTREET_DESK_VISION.md),
[Intelligence Vision](intelligence/WOLVS_INTELLIGENCE_VISION.md).

This document answers: **what is WOLVSTREET, as an institution and a
technology ecosystem?** It describes layers, divisions, how they relate, how
information, capital, research and talent move between them, and where the
boundaries are.

---

## 1. Two kinds of architecture

This document distinguishes two things that are easy to conflate.

| | Institutional architecture | Software architecture |
|---|---|---|
| **Describes** | Layers, products, internal divisions, flows of capital, research and talent, and organisational boundaries | Services, databases, domains, APIs, deployments |
| **Lives in** | This document and the documents below it | [Phase 2 Engineering State](WOLVSTREET_Phase2_Engineering_State.md), the technical notes it references, the product specifications, and §9 of this document at a high level |
| **Changes when** | WOLVSTREET's strategy or structure changes | A scoped engineering task changes the system |

An arrow in an institutional diagram is **not** a software dependency, a data
flow between databases, or a user journey unless it says so. The layers can
reinforce each other as an organisation without their code or data being
coupled (§6).

---

## 2. The system at a glance

```text
                         WOLVSTREET
                              │
          ┌───────────────────┼───────────────────┐
          │                   │                   │
     DEVELOPMENT           CAPITAL           INTELLIGENCE
      (Layer 1)           (Layer 2)           (Layer 3)
          │                   │                   │
   Academy · Lab          WOLVSTREET        WOLVS Intelligence
   Floor · Mind              Desk
          │                   │                   │
          └───────────────────┼───────────────────┘
                              │
                        RESEARCH LOOP
                   Data → Models → Trading
                              │
                       Market feedback
                              │
                              ▼
                    Better intelligence
                              │
                              ▼
                      Better research
                              │
                              ▼
                      Better trading
                              │
                              ▼
          FUTURE INFRASTRUCTURE (Layer 4 — Exploratory)
```

The central idea is that the layers should eventually reinforce one another:

- **Education** produces knowledge, trust and, potentially, talent.
- **Lab** produces structured practice and a research-minded way of working.
- **Desk** produces proprietary research, real market experience and market
  understanding.
- **WOLVS Intelligence** turns data, research and technology into
  intelligence infrastructure.
- **Future financial infrastructure** may, or may not, emerge from accumulated
  research and technical capability.

Layer numbers describe **order of maturity and dependency on capability**,
not importance and not a customer path.

---

## 3. Layers

### 3.1 Layer 1 — Development

**Purpose:** develop people who understand markets, risk and their own
decision-making.
**Nature:** public, customer-facing products.
**Maturity:** Academy — Current (backend) / Near-term (public experience);
Lab — Near-term (specified, not implemented); Floor — Planned;
Mind — Planned.
**Detailed in:** [Product Architecture v2](WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md).

| Product | Role | Verb | Commercial form |
|---|---|---|---|
| **WOLVS Academy** | Open education: free bootcamps, open sessions, workshops, events, registrations, foundational learning, community and credibility | Learn | Free |
| **WOLVS Lab** | Premium digital environment for structured learning, deliberate practice, simulation, research, strategy development, journaling, analytics and performance review | Develop | Paid subscription (price is a hypothesis) |
| **WOLVS Floor** | Premium physical / in-person environment: structured curriculum, professional setting, practical market work | Practice | Paid (price is a hypothesis) |
| **WOLVS Mind** | Trader psychology and wellbeing, delivered responsibly through qualified professionals | Sustain | To be decided |

Rules:

- Academy → Lab → Floor is an optional progression of increasing depth, not a
  mandatory funnel. Each product is independent and owns its own records.
- Mind supports people across the other products; it is not a stage.
- Lab is **not** a funded-trader preparation or evaluation product.
- Online precedes physical: the digital ecosystem is established before
  significant Floor expansion.

### 3.2 Layer 2 — Capital: WOLVSTREET Desk

**Purpose:** WOLVSTREET's internal proprietary quantitative research and
systematic trading operation, using WOLVSTREET's own capital.
**Nature:** internal division. Not a product, not offered to customers.
**Maturity:** Planned (Desk 1.0); Long-term (Desk 2.0); Exploratory (Desk 3.0).
Nothing is implemented.
**Detailed in:** [Desk Vision](desk/WOLVSTREET_DESK_VISION.md).

> **Desk = proprietary quantitative research + systematic trading + trading
> technology + risk management.**

Desk encompasses research, data, simulation, execution, risk and monitoring.
It evolves through three stages:

| Stage | Description | Maturity |
|---|---|---|
| Desk 1.0 | Small-scale systematic proprietary trading with internal capital | Planned |
| Desk 2.0 | Multi-strategy quantitative trading operation | Long-term |
| Desk 3.0 | Advanced quant / market-making direction | Exploratory |

### 3.3 Layer 3 — WOLVS Intelligence

**Purpose:** a long-term proprietary intelligence layer combining market
data, quantitative research, analytics, AI/ML, research tooling, decision
support and institutional knowledge.
**Nature:** internal-first technology layer. External capabilities are a
possible later form, not a current plan.
**Maturity:** Intelligence 0–1 — Planned; 2–3 — Long-term; 4 — Exploratory.
Nothing is implemented.
**Detailed in:** [Intelligence Vision](intelligence/WOLVS_INTELLIGENCE_VISION.md).

WOLVS Intelligence is not "an AI trading bot" and not a prediction engine. It
exists to make research, risk and decisions better informed, with humans
accountable for decisions.

```text
DATA → RESEARCH → WOLVS INTELLIGENCE → DECISION SUPPORT → DESK → MARKET → NEW DATA ↺
```

### 3.4 Layer 4 — Future Financial Network

**Purpose:** an open research question.
**Nature:** R&D direction only. Not a product, division, plan or announcement.
**Maturity:** Exploratory.

The research question is:

> If programmable blockchains become a global financial layer, what
> infrastructure could WOLVSTREET build that provides value beyond existing
> general-purpose chains such as Solana, Sui and Aptos?

The answer is not defined. Themes under consideration include programmable
financial infrastructure, digital assets, settlement, INR and global financial
rails, and **WINR** ("WOLVS in Rupees") as one possible concept. No
architecture, token, chain or protocol is specified, and none should be until
the research question has a credible answer and the regulatory position is
understood. See [Roadmap Phase 7](strategy/WOLVSTREET_LONG_TERM_ROADMAP.md#phase-7--financial-network--winr).

---

## 4. Products, divisions and shared platform

| Category | Members | Public? | Who it serves |
|---|---|---|---|
| **Public products** | Academy, Lab, Floor, Mind | Yes | Participants and members |
| **Internal divisions** | Desk, Intelligence | No (Desk may be *described* publicly — conduct, principles, careers — but not marketed or offered) | WOLVSTREET itself |
| **Shared platform** | Identity (`UserAccount`), the future authenticated Portal, admin operations, shared infrastructure | Identity is used by all products | All products |
| **Research directions** | Future Financial Network, WINR | No | — |

Consequences:

- Every customer relationship belongs to a public product. Desk and
  Intelligence have no customers.
- If an Intelligence capability is ever offered externally, it becomes a
  product and must be adopted into Product Architecture v2, classified for
  regulatory purposes and specified before it is built (Intelligence Vision
  §10).
- WOLVSTREET has one canonical identity. A person has one `UserAccount`;
  product participation is owned by each product domain.

---

## 5. Relationships between layers

| From → To | Relationship | Not a relationship |
|---|---|---|
| Academy → Lab | Optional progression; Academy builds awareness and trust | Entitlement, eligibility or data dependency |
| Lab → Floor | Optional deeper immersion | Mandatory prerequisite (eligibility rules are open) |
| Mind ↔ Academy/Lab/Floor | Support across products | A gate or a stage |
| Development → Desk | Shared culture and methods; a possible long-term talent source through normal hiring (§6.4) | Employment promise, capital allocation, funded account, or use of participant data |
| Desk → Development | Research culture informs what is taught (principles, methods, case studies) | Disclosure of strategies, positions or signals |
| Desk ↔ Intelligence | Intelligence supports Desk research and decision infrastructure; Desk produces data and feedback | Automated trading authority without Desk risk controls |
| Intelligence → Development | Analytics and research tooling may later power Lab features (for example process analytics) | Trade recommendations to members |
| All → Network | Accumulated capability *might* inform future infrastructure research | Any current dependency |

---

## 6. Flows

### 6.1 Information and data flow

```text
Public market data ──▶ Desk research ──▶ Intelligence ──▶ Decision support ──▶ Desk
                             ▲                                                │
                             └─────────────── live results / attribution ◀────┘

Participant data (Academy, Lab, Floor, Mind) ──▶ stays inside its product domain
```

Rules:

1. **Product data stays in its product** unless a documented product decision,
   a consent model and a domain design say otherwise. This preserves the
   existing rule that layer relationships are never implicit data couplings.
2. **Participant data is never a trading input.** Desk must not use Lab
   journals, simulated trades, Academy activity or any participant data to
   inform trading. This is a conflict-of-interest boundary, not only a
   privacy rule.
3. **Mind data is the most sensitive data WOLVSTREET could hold.** It is never
   shared with other products, with Desk or with Intelligence.
4. **Desk information flows outward only as general knowledge** — principles,
   methodology, anonymised or aged research — never as live positions,
   strategies or directional views.
5. Market and reference data may be shared infrastructure (§9.3), because it
   is not participant data.

### 6.2 Capital flow

```text
Product revenue (Lab, Floor, possibly Mind) ──▶ WOLVSTREET operating funds
                                                      │
                                         founder / governance decision
                                                      │
                                                      ▼
                                   Desk allocation (WOLVSTREET's own capital)
                                                      │
                                           risk limits and controls
                                                      │
                                                      ▼
                                                  Markets
```

Rules:

1. Customer payments buy services (education, development infrastructure,
   environment). They are never linked to trading, returns or capital access.
2. Desk trades only WOLVSTREET's own capital. It does not accept, pool or
   manage external capital (Vision §7.1).
3. Allocating capital to Desk is an explicit, recorded decision with a defined
   maximum loss, never an automatic sweep of revenue.
4. Desk results are not used in product marketing.
5. The legal entity that holds Desk capital, and its regulatory position, are
   founder decisions still to be made (Global Strategy §10).

### 6.3 Research flow

The WOLVSTREET research loop is the core of Desk and the main input to
Intelligence:

```text
Market data → Research question → Hypothesis → Data / feature engineering
  → Model / strategy → Backtest → Validation → Paper trading → Risk review
  → Small capital deployment → Live performance → Attribution / failure analysis
  → Research feedback ↺
```

Research outputs flow into: Desk strategies (after review), Intelligence
tooling and knowledge systems, and — in general, non-proprietary form — Academy
and Lab education.

### 6.4 Talent flow

```text
Academy → Lab → Floor → Research / practice → Talent identification
   → Trader / Quant / Engineer → WOLVSTREET Desk (or other WOLVSTREET roles)
```

This is a **possible long-term internal talent-development pipeline**, not a
product feature and not a promise.

- No product sells, implies or guarantees employment, capital allocation or a
  funded account.
- Product records (milestones, profiles, tenure) are not eligibility inputs to
  hiring or to another product (Lab spec LB-22). Hiring is a separate
  employment process that any candidate, from any background, can enter.
- The pipeline is Long-term: it requires Desk to exist and to need people.

---

## 7. Dependencies

| Capability | Depends on |
|---|---|
| Academy public experience | Identity (Current), Academy backend (Current), email delivery and abuse protection (Near-term), public frontend (Current foundation) |
| Lab V1 | Identity; Lab domain design; billing and payment model; instructor operating model; terms |
| Lab simulation / market workspace | Licensed market data; simulation engine; charting infrastructure |
| Floor | Validated online demand; premises; operating model; capital for physical space |
| Mind | Qualified professional practitioners; a defined clinical/non-clinical boundary; privacy and consent model; legal review |
| Desk 1.0 | Legal entity and account structure; brokerage access; market data; research and backtesting infrastructure; risk engine; allocated capital; regulatory and tax advice |
| Intelligence 0–1 | Data platform; research tooling; Desk as first user |
| Intelligence external form | Mature internal Intelligence; product decision; regulatory classification |
| Financial Network | A credible answer to the research question; regulatory clarity; substantial capability and capital |

Two shared dependencies deserve attention because they serve more than one
layer:

- **Market-data infrastructure** is needed by Lab simulation, Desk research
  and Intelligence.
- **Research tooling** (datasets, backtesting, analytics) is needed by Desk
  and Intelligence, and in simplified form could support Lab.

Whether each is built once and shared, or separately per layer, is an open
engineering decision (§9.3).

---

## 8. Boundaries

1. **Public vs internal.** Public products serve customers. Desk and
   Intelligence serve WOLVSTREET. Nothing internal is sold without first
   becoming a product.
2. **Education vs regulated activity.** Education and development products
   stay clearly separate from anything that could be investment advice,
   research recommendations, portfolio management, execution or custody.
3. **Desk information barrier.** Desk strategies, positions, P&L and
   directional views are never exposed through products, content or public
   APIs.
4. **No trading against the community.** Desk does not use participant data,
   and no product steers participants toward instruments or positions.
5. **Maturity boundary.** Long-term and Exploratory capabilities do not shape
   current implementation beyond keeping the architecture compatible with
   them.
6. **Legacy boundary.** Retired concepts — funded-trader evaluations,
   payouts, the three-month paid course, the WOLVS social trading network —
   are not reintroduced through the new layers.

---

## 9. Software architecture (high level)

### 9.1 Current (product platform)

- **Modular monolith.** One FastAPI backend (SQLModel, PostgreSQL, Alembic
  migrations), one identity system, one database, domain boundaries expressed
  in models, services, routes and access modules.
- **Identity:** one Layer 1 `UserAccount` per person, with platform roles
  `STAFF`, `MENTOR` and `ADMIN` only (an ordinary identity holds none; the
  v1 `MEMBER` role is retired); server-managed cookie sessions on
  `app.wolvstreet.com` (the v1 JWT/bearer authentication is retired);
  credential-bound email verification; contextual account acquisition
  (`POST /auth/register`). Identity ≠ product membership ≠ authorisation. The
  [Layer 1 Authentication & Identity Architecture](WOLVSTREET_Layer1_Authentication_Identity_Architecture.md)
  is authoritative.
- **Academy V1 backend:** events, sessions, registrations, attendance (with
  correction audit), resources, operational reporting, and public /
  participant / admin APIs under `/api/v1/academy`.
- **Frontend:** one React + Vite application on the C3 visual foundation:
  home, five environment pages (Academy, Lab, Floor, Mind, Desk), About and
  Access.
- **Engineering workflow:** `main` = stable; `dev` = staging/integration;
  task branches for isolated work; PR → `dev`; meaningful release → `main`.
  Backend tests, frontend tests, lint and build checks, and a PostgreSQL
  migration job are the gates.

The authoritative detail is the
[Phase 2 Engineering State](WOLVSTREET_Phase2_Engineering_State.md).

### 9.2 Planned and long-term systems

| System | Maturity | Architectural direction |
|---|---|---|
| Lab V1 domains | Near-term | Inside the modular monolith, as a Lab-owned domain |
| Lab simulation | Planned | Separate, modular market/simulation domain; not coupled to Lab membership records |
| Desk research and trading systems | Planned | **Isolated from the customer-facing platform** — separate deployment, credentials and data stores — because trading systems carry capital risk and need a smaller attack surface and independent failure modes |
| Intelligence | Planned → Long-term | Internal platform built around Desk's research data first |
| Network | Exploratory | None |

The isolation of Desk from the product platform is a direction, not a final
design. It is decided in the first Desk technical-architecture task.

### 9.3 Open software decisions

- Whether market-data infrastructure is shared between Lab simulation and
  Desk research, or kept separate.
- Where the research environment runs and how research data is versioned.
- The authenticated Portal's location (path or domain).
- Whether Intelligence starts as a set of Desk tools or as its own platform.

---

## 10. Terminology

| Term | Meaning |
|---|---|
| **WOLVSTREET** | The parent institution. |
| **WOLVS Academy / Lab / Floor / Mind** | The public development products. The `WOLVS` prefix marks a product. |
| **WOLVSTREET Desk** ("Desk") | The internal proprietary quantitative research and systematic trading division. Earlier documents call it "WOLVS Desk"; the name changes because Desk is a division of the institution, not a product. |
| **WOLVS Intelligence** ("Intelligence") | The internal-first intelligence layer. |
| **Future Financial Network** | The Layer 4 research direction. "WOLVSTREET Network" in earlier documents. |
| **WINR** | "WOLVS in Rupees" — an exploratory concept within Layer 4. Not a product, token or plan. |
| **Development layer** | Layer 1. Replaces "Participation layer" from the earlier Long-Term Ecosystem Vision, and now explicitly includes Mind. |
| **Research loop** | The hypothesis-driven cycle from question to deployment and back (§6.3). |
| **Portal** | The future authenticated user environment. |

---

## 11. Canonical implementation and retired architecture

> **Canonical implementation boundary.** WOLVSTREET's current implementation
> is based on the **v2 backend** and the **C3 frontend foundation**. Legacy v1
> architecture is historical and superseded. New engineering work must not
> derive requirements from retired v1 architecture unless a specific
> historical reference is required.
>
> There is no choice between old and new frontend, old and new backend, or
> legacy and current architecture: the legacy architecture is **retired** and
> is not an alternative design path. Retired documents live in
> [docs/archive/](archive/README.md).

| Area | Canonical (current) | Retired (historical only) |
|---|---|---|
| Backend | v2 backend: modular monolith, `UserAccount` identity, domain-owned participation, fresh V2 migration baseline | Legacy `Student`/`Enrollment`/`Lead` model, course billing, consent pipeline, evaluations, rewards/payouts, 20-revision legacy migration lineage |
| Frontend | C3 foundation: bone/ink palette, ultramarine for state only, Archivo, no product colours | Legacy public site and admin console, five-hue product colour system, Inter/DM Sans dark theme |
| Product model | Product Architecture v2.1 (§3.1–§3.3 above) | Paid three-month Academy, funded-trader-preparation Lab, WOLVS social trading network, Trade N Butter, Desk traders/payouts, Intelligence as an external premium product |
| Institutional model | This document | The four-layer model of the archived Long-Term Ecosystem Vision |

Two rules from retired documents remain valid and now live in current
documents: the modular-monolith principle (§9.1) and the
[UTC timestamp persistence rule](database-provisioning.md#utc-timestamp-persistence).
