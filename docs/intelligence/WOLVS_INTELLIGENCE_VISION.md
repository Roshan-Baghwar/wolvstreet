# WOLVS Intelligence — Vision

> Status: Foundational
> Scope: Internal
> Last Updated: 2026-09-30
> Source of Truth: Yes — for the purpose, principles and maturity of WOLVS Intelligence
> Maturity: Planned (Intelligence 0–1) · Long-term (Intelligence 2–3) · Exploratory (Intelligence 4 and any external form). **Nothing described here is implemented.**

**Derives from:** [WOLVSTREET_VISION.md](../WOLVSTREET_VISION.md),
[WOLVSTREET_ARCHITECTURE.md](../WOLVSTREET_ARCHITECTURE.md) §3.3.
**Product boundary:** [Product Architecture v2 §31](../WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md#31-wolvs-intelligence).
**Related:** [Desk Vision](../desk/WOLVSTREET_DESK_VISION.md),
[Long-Term Roadmap](../strategy/WOLVSTREET_LONG_TERM_ROADMAP.md) Phase 5.

---

## 1. Definition

**WOLVS Intelligence is WOLVSTREET's long-term proprietary intelligence
layer.** It is intended to combine:

- market data;
- quantitative research;
- analytics;
- AI and machine learning;
- research tooling;
- decision-support systems;
- portfolio and trading intelligence;
- internal institutional knowledge.

into infrastructure that helps WOLVSTREET understand markets, manage risk and
make better-informed decisions.

It is **internal-first**. Its first and most demanding user is WOLVSTREET
Desk. Whether any part of it is ever offered externally is a later decision
(§10).

### 1.1 Current state

Nothing exists. There is no data platform, no research tooling, no model and
no dashboard. The first Intelligence capabilities are expected to emerge from
the research infrastructure built for Desk (Roadmap Phase 2), not as a
separate project.

### 1.2 What WOLVS Intelligence is not

- **Not an AI trading bot.** It does not trade. Any trading happens through
  Desk, inside Desk's risk controls.
- **Not a prediction machine or oracle.** It does not claim to know what
  markets will do.
- **Not an AI wrapper.** Its value is meant to come from WOLVSTREET's own data,
  research, methods and integration, not from a thin interface over a general
  model.
- **Not a copy of BlackRock Aladdin or Bloomberg.** Those are references for
  what an intelligence system can mean to an institution, not templates.
- **Not a current product.** It has no customers.

---

## 2. Why it could become strategically important

1. **Compounding.** Data, research results, tooling and institutional
   knowledge accumulate. A system that organises them makes each new research
   question cheaper to answer.
2. **Decision quality.** Desk's edge, if it ever has one, depends on the
   quality of research and risk decisions. Intelligence is where that quality
   is built into systems.
3. **Institutional memory.** A research culture that records every hypothesis,
   test and failure needs a system to hold and retrieve that knowledge.
4. **Leverage across the ecosystem.** The same analytical foundations could
   later support Lab (process analytics for members) and, possibly, external
   users.
5. **Defensibility.** Proprietary data, research history and integrated
   tooling are harder to replicate than any single model.

These are reasons it *could* matter. Whether it does depends on Desk and the
research infrastructure succeeding first.

---

## 3. Philosophy

1. **Humans decide; systems inform.** Intelligence produces analysis and
   decision support. Accountable people — or Desk's rule-based systems with
   their risk controls — make decisions.
2. **Data integrity before intelligence.** The hard problem is not AI. It is
   **data normalisation, integrity, reconciliation and trust**. Nothing
   intelligent can be built on data that is wrong.
3. **Deterministic before probabilistic.** Calculations that can be exact —
   positions, exposures, P&L, risk metrics — are computed deterministically.
   AI is used where judgement, synthesis or pattern recognition genuinely
   helps.
4. **Explainable and reproducible.** Every output can be traced to its inputs,
   its model version and its assumptions.
5. **Provenance.** Every fact carries its source. AI-generated content is
   labelled and cites what it is based on.
6. **Measured usefulness.** A capability is kept if it demonstrably improves
   research or decisions, not because it is impressive.
7. **Security and privacy by design.** Access controls, isolation and audit
   trails from the first version.

---

## 4. Conceptual architecture

```text
Raw data (market, reference, research results, internal records)
   ↓
Data engine            collect · normalise · validate · reconcile · version
   ↓
Feature / factor engine
   ↓
Research · risk · portfolio engines        deterministic analytics
   ↓
AI-assisted reasoning layer                synthesis, search, explanation
   ↓
Decision support                           dashboards, briefs, alerts
   ↓
Human review / Desk rules and risk controls
   ↓
Action (Desk) → market → new data ↺
```

This conceptual chain originated in Product Architecture v2.0 and remains the
intended shape. The relationship with Desk forms a loop:

```text
DATA
 ↓
RESEARCH
 ↓
WOLVS INTELLIGENCE
 ↓
DECISION SUPPORT
 ↓
DESK
 ↓
MARKET
 ↓
NEW DATA
 ↺
```

---

## 5. Capability areas

All are potential future components. None is implemented.

| Area | Scope | First user |
|---|---|---|
| **Market intelligence** | Structured views of market state: prices, volatility, regimes, events, cross-asset relationships | Desk |
| **Quantitative intelligence** | Factor analytics, strategy analytics, statistical tooling | Desk |
| **Research infrastructure** | Datasets, backtesting, experiment tracking, research log, reproducibility | Desk |
| **Risk intelligence** | Exposure, concentration, correlation, stress scenarios, limit utilisation, liquidity | Desk |
| **Portfolio intelligence** | Portfolio construction, attribution, strategy interaction | Desk |
| **AI / ML** | ML research models; AI-assisted research (literature and data search, summarisation, code assistance, anomaly explanation) | Desk, research |
| **Knowledge systems** | Searchable institutional memory: research notes, decisions, incidents, post-mortems | Whole institution |
| **Internal decision support** | Dashboards, briefs, alerts, review workflows | Desk, founders |
| **Trader intelligence** | Process analytics on decision behaviour (risk consistency, rule adherence, behaviour after losses) | Lab members (only as a Lab feature, on their own data, with consent) |
| **Alternative data** | Non-traditional datasets, evaluated for quality, licensing and usefulness | Desk (Long-term) |
| **Institutional dashboards** | Consolidated views across research, risk and operations | Management |

A note on **trader intelligence**: process analytics for Lab members (Product
Architecture v2 §20 Level 6, §24 WOLVS Review) would reuse Intelligence
*technology*, but it runs inside the Lab product on the member's own data. It
never flows to Desk (Architecture §6.1).

---

## 6. AI and machine learning

AI and ML are treated as research tools with specific risks.

**Where they may help**

- searching and synthesising research, documentation and institutional
  knowledge;
- assisting with data cleaning, feature engineering and code;
- explaining anomalies and summarising monitoring data;
- ML models for specific, well-defined prediction or classification tasks
  within the Desk research lifecycle.

**Controls**

- ML models are strategies or strategy components. They go through the same
  research lifecycle and validation standards as any other (Desk Vision §4).
- Generative AI outputs are decision support, never decisions. They cite
  sources and are checked where they matter.
- No AI system has authority to place orders, change limits or allocate
  capital.
- Model versions, prompts, inputs and outputs used in material decisions are
  logged.
- Sensitive data is not sent to external AI services without an explicit
  data-handling decision. Participant data, and especially Mind data, is
  never used.

---

## 7. What WOLVSTREET learns from large financial intelligence systems

Systems such as BlackRock's Aladdin show what an intelligence platform can mean
to an institution. The general lessons WOLVSTREET takes:

- **A common data foundation** across research, risk, portfolio and
  operations is worth more than many disconnected tools.
- **Risk understanding is the core**, not an add-on.
- **Workflow matters** as much as analytics: reviews, approvals, audit trails.
- **Trust takes years.** Such platforms earn their position through
  reliability, not features.

What WOLVSTREET does not take: their scope, their client model or their
design. The intended direction is a next-generation intelligence layer built
around WOLVSTREET's own research, data, technology and ecosystem, designed for
the AI era from the start.

---

## 8. Maturity model

| Level | Name | Capabilities | Depends on | Maturity |
|---|---|---|---|---|
| **Intelligence 0** | Data + dashboards | Reliable market-data ingestion and storage; data-quality checks; basic dashboards of market and research state | Research infrastructure (Roadmap Phase 2) | Planned |
| **Intelligence 1** | Analytics + research tooling | Backtesting and experiment tracking; risk and performance analytics; research log and strategy register; attribution | Intelligence 0; Desk 1.0 | Planned |
| **Intelligence 2** | AI-assisted research | Knowledge system over research history; AI-assisted search, summarisation and code; anomaly explanation; monitoring briefs | Intelligence 1; meaningful research history | Long-term |
| **Intelligence 3** | Integrated quantitative intelligence | One data foundation across research, risk, portfolio and monitoring; ML research; regime and exposure intelligence; decision-support workflows | Desk 2.0; institutional-quality data; a team | Long-term |
| **Intelligence 4** | Institutional intelligence platform | A mature, secure, governed platform that could serve the whole institution and, possibly, external users | Intelligence 3; proven reliability; product decision | Exploratory |

Rules:

- A level is reached only when its capabilities are in real use, not when
  they are designed.
- **Do not attempt** AI-assisted research (Level 2) before the data and
  analytics of Levels 0–1 are reliable.
- **Do not attempt** any external offering before Level 3 is proven
  internally.

---

## 9. Relationships

| With | Relationship |
|---|---|
| **Desk** | First user and co-designer. Intelligence supports Desk research and decisions; Desk supplies data, feedback and requirements. Desk risk controls always sit between Intelligence and the market. |
| **Lab** | Intelligence technology may later power Lab process analytics (trader intelligence) and simulation analytics, as Lab features on members' own data. Lab data never flows into Intelligence for Desk use. |
| **Academy** | Possibly research-grade educational content and data visualisation. No data relationship. |
| **Mind** | None. Mind data is never used. |
| **Future financial infrastructure** | If WOLVSTREET ever researches programmable financial infrastructure seriously, the data, risk and integrity capabilities built here would be a prerequisite. This is Exploratory. |

---

## 10. Potential external capabilities (deferred)

WOLVS Intelligence is internal. It is not a public product, and it is not
being designed as one.

Product Architecture v2.0 once defined Intelligence as a separate premium
product for professional investors. That product definition is **retired**
([Product Architecture v2 §31](../WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md#31-wolvs-intelligence))
and is not a design input. If WOLVSTREET ever considers offering an
Intelligence capability externally, it would be a **new product decision**,
taken on its own merits, long after the internal layer is proven.

Conditions before any external offering is considered:

1. Intelligence 3 is proven in internal use.
2. A product decision is recorded in Product Architecture v2.
3. The offering is classified for regulatory purposes (v2 §54). Portfolio
   analytics, research and decision support for third parties can border on
   investment advice or research-analyst activity; the boundary must be
   understood before building.
4. Data security, isolation, encryption, audit and disaster-recovery standards
   suitable for client data are in place.
5. Desk information barriers are designed so that client data can never reach
   Desk.

---

## 11. Open questions

These carry forward the R&D questions from the earlier Long-Term Ecosystem
Vision, and add new ones.

- What does a financial intelligence system look like if designed from the
  ground up in the AI era?
- How should AI reasoning, agents and simulation support — rather than
  replace — human financial decisions?
- What role could alternative and on-chain data play alongside market data?
- Should Intelligence begin as a set of Desk tools or as its own platform
  (Architecture §9.3)?
- Which components should be built, and which bought or adopted from
  open-source tools?
- If an external form ever exists, who is its user, and what does it offer
  that existing platforms do not?
