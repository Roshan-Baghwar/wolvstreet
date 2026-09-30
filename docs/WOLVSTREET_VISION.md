# WOLVSTREET — Vision

> Status: Foundational
> Scope: Internal
> Last Updated: 2026-09-30
> Source of Truth: Yes — for purpose, beliefs and institutional direction
> Maturity: Mixed — every forward-looking statement carries a maturity label (§2)

This is the highest-level WOLVSTREET document. It explains why WOLVSTREET
exists, what it believes, and what institution it is trying to become. It
should be readable on its own. Every other foundational document derives from
it (§12).

It is a founder-level source of truth, not marketing copy. Nothing in it is a
public claim, a promise to any customer, or a statement of capabilities that
WOLVSTREET does not have.

---

## 1. The short version

WOLVSTREET is a founder-led project building toward a long-term financial
technology institution. Its work spans four areas that are intended to
reinforce one another over time:

1. **Development** — educating and developing people who work with markets
   (WOLVS Academy, WOLVS Lab, WOLVS Floor, WOLVS Mind).
2. **Capital** — an internal proprietary quantitative research and systematic
   trading operation using WOLVSTREET's own capital (WOLVSTREET Desk).
3. **Intelligence** — an intelligence layer that turns data, research and
   technology into decision support (WOLVS Intelligence).
4. **Infrastructure** — an exploratory research question about whether
   programmable financial infrastructure is something WOLVSTREET could
   eventually contribute to (the Future Financial Network).

**Today, WOLVSTREET is at the beginning of the first area.** It has a real
software foundation (identity, a free Academy backend, a public website
foundation) and a set of product specifications. It has no Desk trading
operation, no intelligence platform, no paid product in operation, no
regulatory permissions, and no team, trading capital or track record
documented as part of WOLVSTREET. Everything beyond the current software is
direction, not fact.

The founding principle is:

> **Capital is sacred. Rules come before emotions.**

---

## 2. Maturity labels

All foundational documents use the same five labels. A statement without a
label is either a belief/principle or describes the present.

| Label | Meaning | Can it drive engineering today? |
|---|---|---|
| **Current** | Exists today in the repository or in operation. | Already does. |
| **Near-term** | The next scoped work; specified or being specified. | Yes, through a scoped task derived from Product Architecture v2 or a product specification. |
| **Planned** | Intended, with a defined shape, but not yet scheduled. | No. It shapes extensibility decisions only. |
| **Long-term** | A direction that depends on earlier stages succeeding. | No. |
| **Exploratory** | A research question. It may never become a product, division or plan. | No. |

A capability moves up a label only through an explicit, written decision. For
product capabilities that decision is recorded in
[Product Architecture v2](WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md) first.

---

## 3. Why WOLVSTREET exists

Most people who engage with financial markets meet them through the worst
parts of the industry: signal groups, profit screenshots, lifestyle marketing,
paid "challenges" and courses that sell outcomes rather than understanding.
The result is predictable. People treat markets as a lottery, capital is lost
without learning, and the idea of disciplined, professional market work is
drowned out.

At the other end, serious market institutions — quantitative trading firms,
research-driven asset managers, financial technology companies — are built on
the opposite habits: rules, research, risk limits, measurement, technology and
humility about what is known. Their culture is largely invisible to the people
most exposed to the retail version.

WOLVSTREET exists to build an institution around the second set of habits, and
to make those habits learnable.

It aims to do this in two directions at once:

- **Outward:** educate and develop people so they understand markets, risk and
  their own decision-making — without selling them signals, promises or
  dependency.
- **Inward:** build its own capability to research markets, deploy capital
  responsibly and build financial technology, so that what it teaches is
  grounded in how it actually operates.

---

## 4. Mission

> **Build a disciplined, research-driven financial institution: develop
> people who understand markets, operate WOLVSTREET's own capital through
> systematic research and risk control, and build the technology and
> intelligence that make both better.**

## 5. Vision

> **The long-term direction is for WOLVSTREET to become a globally relevant
> financial technology institution, known for the seriousness of its
> research, the discipline of its capital, the quality of its technology, and
> the people it develops.**

This is an aspiration (Long-term), not a forecast.

---

## 6. Beliefs

These are the convictions the rest of the architecture follows from.

1. **Capital is sacred.** Capital is a responsibility before it is an
   opportunity. Preserving it comes before growing it.
2. **Rules come before emotions.** Decisions about capital should be governed
   by rules written before the decision, not by excitement, fear or
   narrative.
3. **Capability, not dependency.** WOLVSTREET develops people's own judgement.
   It does not tell anyone what trade to take.
4. **Process over outcome.** A good decision can lose money and a bad one can
   make money. WOLVSTREET measures the quality of decisions and processes, not
   individual results.
5. **Evidence over conviction.** Market ideas are hypotheses. They are tested,
   measured, challenged and discarded when the evidence says so.
6. **Risk is designed, not discovered.** Limits, controls and kill switches are
   built before capital is deployed, not after a loss.
7. **Technology is leverage for discipline.** Good systems make disciplined
   behaviour the default and undisciplined behaviour visible.
8. **Credibility is earned by demonstration.** WOLVSTREET shows its
   seriousness through what it builds and how it behaves, not by claiming it.
9. **Honesty about maturity.** WOLVSTREET says clearly what exists, what is
   planned and what is only an idea.

---

## 7. Philosophies

### 7.1 Capital philosophy

- WOLVSTREET's own capital is deployed only through WOLVSTREET Desk, only
  through systematic, documented processes, and only within predefined risk
  limits.
- Capital deployment is the *last* step of a research process, never the
  first (§7.3).
- Small, controlled deployment precedes scale. Scale is earned by evidence over
  time, not by a good month.
- WOLVSTREET does not accept, pool or manage other people's capital. Doing so
  would be a different business with different legal obligations, and is out
  of scope unless and until the necessary legal, regulatory and business
  structure exists (see [Global Strategy](strategy/WOLVSTREET_GLOBAL_STRATEGY.md)).
- No product sells access to WOLVSTREET capital, trading results or funded
  accounts.

### 7.2 Technology philosophy

- Build systems that are correct, testable, auditable and reproducible before
  building systems that are fast or clever.
- Prefer boring, well-understood infrastructure (the current stack is FastAPI,
  SQLModel, PostgreSQL, Alembic, React) until a real requirement demands
  otherwise.
- Build proprietary technology where it creates durable advantage — research
  tooling, risk systems, data quality, decision support — and use established
  infrastructure elsewhere (charting, brokerage, market-data vendors).
- Do not build future complexity early. Keep today's architecture compatible
  with plausible futures without implementing them.
- AI and machine learning are tools for research, analysis and decision
  support. WOLVSTREET does not treat any model as an oracle.

### 7.3 Research philosophy

WOLVSTREET aims to build a scientific research culture. The unit of work is a
testable hypothesis, not an opinion about direction.

```text
Question → Hypothesis → Data → Model / Strategy → Backtest → Validation
   → Paper trading → Risk review → Small deployment → Live monitoring
   → Attribution / failure analysis → Research feedback ↺
```

The loop is described fully in the
[Desk Vision](desk/WOLVSTREET_DESK_VISION.md). Its principles are:

- a strategy is a hypothesis that has survived testing so far, not a truth;
- most hypotheses should fail, and failure is recorded as knowledge;
- out-of-sample evidence matters more than in-sample fit;
- transaction costs, slippage and capacity are part of the hypothesis;
- live performance is compared honestly against expectation, and
  underperformance is investigated rather than explained away.

Systematic and quantitative methods do not automatically produce profits. They
make it possible to learn from outcomes rigorously.

### 7.4 Trader-development philosophy

- Education should not require anyone to buy into WOLVSTREET first. WOLVS
  Academy is free.
- Development is measured, not consumed: Knowledge → Practice → Application →
  Measurement → Feedback → Development.
- The aim is increasing independence. A developed person can evaluate their
  own decisions without WOLVSTREET.
- Psychology and wellbeing are part of professional practice, not an
  afterthought (WOLVS Mind).
- The development products teach the same habits that govern WOLVSTREET's own
  capital: hypotheses, risk limits, journaling, review.

---

## 8. Institutional positioning

WOLVSTREET positions itself as a **financial technology and research
institution that contains education and development products**, not as an
education business that talks about trading.

The desired standard is set by serious institutions. Quantitative trading
firms such as Jane Street, Optiver and Tower Research are references for
research culture, risk discipline and technology. Asset managers such as
BlackRock, and systems such as Aladdin, are references for how an institution
can turn data and risk understanding into infrastructure. These are references
for *what can be learned*, not claims of comparable scale, and WOLVSTREET does
not copy their businesses, branding or interfaces.

The brand should feel institutional, restrained, technological and credible.
It avoids casino aesthetics, neon crypto styling, generic SaaS gradients,
wealth imagery and exaggerated performance claims.

---

## 9. What WOLVSTREET is not

These boundaries are binding across every document and product.

WOLVSTREET is **not**:

- a signal seller or trade-call service;
- a guaranteed-profit, guaranteed-income or guaranteed-return business;
- a "get rich quick" course business or a generic online course business;
- a funded-trader evaluation or "challenge" seller;
- a retail prop-firm marketing operation;
- a social-media trading-guru or lifestyle/luxury trading brand;
- a platform built around profit screenshots, supercars or exaggerated P&L;
- a brokerage, and it does not custody customer funds;
- an asset manager, fund or portfolio manager — unless and until the relevant
  legal, regulatory and business structure exists;
- an investment adviser or research-recommendation service;
- merely a crypto company;
- merely an AI wrapper;
- a high-frequency trading or market-making firm today;
- a provider of any regulated financial service it is not authorised to
  provide.

---

## 10. Long-term ambition

The long-term ambition (Long-term / Exploratory) is an institution in which:

- the development products have educated a large number of people honestly
  and developed some into serious practitioners;
- WOLVSTREET Desk operates a disciplined, multi-strategy quantitative trading
  operation with its own capital, strong risk systems and a genuine research
  culture;
- WOLVS Intelligence has become the internal technology layer that connects
  WOLVSTREET's data, research, risk and knowledge — and possibly a capability
  others can use;
- WOLVSTREET has earned enough research depth and technical capability to ask
  seriously whether it can contribute to programmable financial
  infrastructure.

Each stage has to be earned by the previous one. The order in the
[Long-Term Roadmap](strategy/WOLVSTREET_LONG_TERM_ROADMAP.md) is deliberate:
development and research infrastructure first, capital second, intelligence
third, infrastructure last.

---

## 11. Founder narrative

WOLVSTREET began as a trading-education idea and has outgrown it. The early
product concepts — a paid three-month course, funded-trader preparation — were
deliberately retired because they pointed toward the parts of the industry
WOLVSTREET wants to stand apart from.

What remains is a simple thesis. Markets reward discipline, research and
technology over the long run, and punish emotion, leverage and narrative. An
institution built entirely around the first set of qualities — in how it
educates, how it trades its own capital and how it builds technology — could
become something substantially more valuable than a course business.

The path is long and uncertain. WOLVSTREET is currently a founder-led project:
a codebase, a public website foundation and a set of documents. The intent is to build the institution the way its
principles demand: step by step, measured, with capital and credibility
treated as things to be preserved.

---

## 12. Documentation hierarchy

```text
WOLVSTREET_VISION.md                 Why WOLVSTREET exists
        │
        ▼
WOLVSTREET_ARCHITECTURE.md           What WOLVSTREET is
        │
        ├───────────────────────┐
        ▼                       ▼
PRODUCT ARCHITECTURE v2        GLOBAL STRATEGY
What users interact with       How it could compete and expand
        │                       │
        │                       ▼
        │                  LONG-TERM ROADMAP
        │                  How capabilities could evolve
        │
        ├───────────────────────┐
        ▼                       ▼
      DESK VISION          INTELLIGENCE VISION
Proprietary research       Data / AI / research intelligence
and trading
```

| Document | Answers |
|---|---|
| [WOLVSTREET_VISION.md](WOLVSTREET_VISION.md) | Why WOLVSTREET exists, what it believes, what it is trying to become |
| [WOLVSTREET_ARCHITECTURE.md](WOLVSTREET_ARCHITECTURE.md) | The institution's layers, divisions, flows and boundaries |
| [WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md](WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md) | The products people use: definitions, journeys, boundaries, implementation state |
| [strategy/WOLVSTREET_GLOBAL_STRATEGY.md](strategy/WOLVSTREET_GLOBAL_STRATEGY.md) | How WOLVSTREET could compete, differentiate and expand |
| [strategy/WOLVSTREET_LONG_TERM_ROADMAP.md](strategy/WOLVSTREET_LONG_TERM_ROADMAP.md) | The phases through which capabilities could evolve |
| [desk/WOLVSTREET_DESK_VISION.md](desk/WOLVSTREET_DESK_VISION.md) | The proprietary quantitative research and trading operation |
| [intelligence/WOLVS_INTELLIGENCE_VISION.md](intelligence/WOLVS_INTELLIGENCE_VISION.md) | The intelligence layer |

**Rules of precedence**

1. A lower document may add detail but may not contradict a higher one. If
   they conflict, the higher document wins and the lower one is corrected.
2. **Foundational is not the same as implementation scope.** These documents
   set direction. Only capabilities labelled *Current* or *Near-term* and
   adopted into Product Architecture v2 or a product specification can drive
   engineering work.
3. Product behaviour detail lives in the product specifications
   ([Academy](WOLVS_Academy_Product_Specification.md),
   [Lab](WOLVS_Lab_Product_Specification.md)), which derive from Product
   Architecture v2.
4. The current engineering state lives in
   [WOLVSTREET_Phase2_Engineering_State.md](WOLVSTREET_Phase2_Engineering_State.md)
   and the technical notes it references.
5. Conversation is not a source of truth. A decision counts only once it is
   written into these documents.

> **Canonical implementation boundary.** WOLVSTREET's current implementation
> is based on the **v2 backend** and the **C3 frontend foundation**. Legacy v1
> architecture is historical and superseded. New engineering work must not
> derive requirements from retired v1 architecture unless a specific
> historical reference is required.
>
> There is no choice between old and new frontend, old and new backend, or
> legacy and current architecture: the legacy architecture is **retired** and
> is not an alternative design path. Retired documents live in
> [docs/archive/](archive/README.md), each marked RETIRED; none is a source of
> truth or a design input.
>
> *Terminology:* "V1" in the Academy and Lab specifications ("Lab V1",
> "Academy V1") means the **first release scope of the current v2 products**,
> not the retired legacy architecture.

```text
LEGACY / V1 ARCHITECTURE  →  RETIRED  →  NO LONGER A DESIGN INPUT

CURRENT CANONICAL IMPLEMENTATION
    ├── v2 backend   (FastAPI · SQLModel · PostgreSQL · Alembic)
    └── C3 frontend  (React · Vite · C3 foundation)
```

The earlier [Long-Term Ecosystem Vision](archive/WOLVSTREET_Long_Term_Ecosystem_Vision.md)
is superseded by this set and archived.
