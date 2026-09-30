# WOLVSTREET Desk — Vision

> Status: Foundational
> Scope: Internal
> Last Updated: 2026-09-30
> Source of Truth: Yes — for the purpose, principles, research process, risk architecture and maturity of WOLVSTREET Desk
> Maturity: Planned (Desk 1.0) · Long-term (Desk 2.0) · Exploratory (Desk 3.0). **Nothing described here is implemented.**

**Derives from:** [WOLVSTREET_VISION.md](../WOLVSTREET_VISION.md),
[WOLVSTREET_ARCHITECTURE.md](../WOLVSTREET_ARCHITECTURE.md) §3.2.
**Product boundary:** [Product Architecture v2 §30](../WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md#30-wolvstreet-desk).
**Related:** [WOLVS Intelligence Vision](../intelligence/WOLVS_INTELLIGENCE_VISION.md),
[Long-Term Roadmap](../strategy/WOLVSTREET_LONG_TERM_ROADMAP.md) Phases 2–4 and 6.

---

## 1. Definition

**WOLVSTREET Desk is WOLVSTREET's internal proprietary quantitative research
and trading operation.**

> **Desk = proprietary quantitative research + systematic trading + trading
> technology + risk management.**

### 1.1 Mission

> **Build and operate systematic, research-driven trading systems using
> WOLVSTREET capital.**

### 1.2 Current state

There is no Desk today. No Desk systems exist in the repository, no capital
has been allocated to Desk, no strategy has been approved, and there is no
track record. This document defines what Desk should be and how it should be
built, so that the first steps are taken in the right order and with the right
controls.

### 1.3 What Desk is not

- **Not a product.** Desk has no customers and sells nothing.
- **Not a prop-firm model.** It does not sell evaluations, challenges or
  funded accounts, and it does not allocate capital to outside traders.
- **Not an asset manager or fund.** It trades only WOLVSTREET's own capital and
  accepts no external money (§13).
- **Not a signal source.** Its views, positions and strategies are never
  published or shared with product participants.
- **Not discretionary excitement.** Desk does not trade because something
  "looks bullish".
- **Not an HFT or market-making firm today.** Those are an exploratory
  long-term direction (Desk 3.0), not a current capability or commitment.
- **Not a guarantee.** Quantitative and systematic methods do not
  automatically produce profits. Most research ideas are expected to fail.

---

## 2. Principles

| # | Principle | In practice |
|---|---|---|
| D1 | **Capital preservation** | The first objective is not losing capital irrecoverably. Every strategy and the Desk as a whole have a defined maximum loss. |
| D2 | **Scientific research** | Ideas are hypotheses. They are tested against data, and the test is designed before the result is seen. |
| D3 | **Measurable hypotheses** | A strategy states what it expects to happen, why, how it will be measured, and what result would falsify it. |
| D4 | **Risk-first thinking** | Limits and controls are designed before a strategy is deployed, not after a loss. |
| D5 | **Systematic decision-making** | Entries, exits, sizing and risk actions follow written rules. Manual intervention is an exception, logged and reviewed. |
| D6 | **Technology** | Research, execution, risk and monitoring are software systems: versioned, tested and reproducible. |
| D7 | **Internal transparency** | Every strategy's research, assumptions, live results and failures are recorded and visible internally. Nothing is hidden because it is embarrassing. |
| D8 | **Continuous feedback** | Live results are compared with expectation, and the difference feeds back into research. |
| D9 | **No emotional capital deployment** | No capital is deployed, increased or held because of conviction, a narrative, or a recent win or loss. Limits are never changed intraday in response to P&L. |

The Desk expression of the WOLVSTREET principle:

> **Capital is sacred. Rules come before emotions.**

---

## 3. What Desk learns from serious trading institutions

Firms such as Jane Street, Optiver and Tower Research are references for the
*type* of institution and culture WOLVSTREET aims to build, not claims about
comparable scale, and not businesses to copy. The lessons WOLVSTREET takes are
general ones widely associated with serious quantitative firms:

- **Research culture over star traders.** Knowledge is shared, ideas are
  challenged, and decisions are reasoned out collaboratively.
- **Risk discipline as identity.** Risk management is part of how the firm
  thinks, not a department that says no.
- **Technology as the core asset.** Research tooling, data, execution and
  monitoring systems compound over time.
- **Probabilistic thinking.** Positions are expected-value decisions made
  under uncertainty, sized to survive being wrong.
- **Talent development.** Serious firms invest heavily in developing people.
  This aligns with WOLVSTREET's development layer.

What WOLVSTREET does **not** take: the assumption that it can compete in
their markets, at their speed or scale, any time soon.

---

## 4. The research lifecycle

Every strategy passes through the same lifecycle. Each stage has a gate; a
strategy that fails a gate goes back to research or is retired.

```text
Question
  → Data
  → Hypothesis
  → Model
  → Backtest
  → Validation
  → Simulation (paper trading)
  → Risk Review
  → Small Deployment
  → Live Monitoring
  → Attribution
  → Research Feedback ↺
```

| Stage | Purpose | Gate to proceed |
|---|---|---|
| **Question** | A precise research question about market behaviour | The question is specific and testable |
| **Data** | Identify and assess the data needed | Data exists, is point-in-time correct, and its quality and biases are understood |
| **Hypothesis** | State the expected effect, its economic rationale, and what would falsify it | Written down *before* testing, including the evaluation metric |
| **Model** | Express the hypothesis as rules or a model; engineer features | Rules are fully specified; no discretionary steps |
| **Backtest** | Test on historical data with realistic costs | Costs, slippage and constraints modelled; no look-ahead; results recorded whether good or bad |
| **Validation** | Challenge the result | Out-of-sample / walk-forward evidence; robustness to parameters; multiple-testing awareness; Monte Carlo and stress scenarios |
| **Simulation** | Paper trade on live data | Live behaviour is consistent with backtest expectation over a pre-agreed period |
| **Risk Review** | Independent review of limits and failure modes | Limits defined (§8); kill criteria agreed; operational risks addressed |
| **Small Deployment** | Real capital, deliberately small | Capital at risk is capped at a level where total loss is acceptable |
| **Live Monitoring** | Operate with continuous oversight | Live metrics within expected ranges; no breaches |
| **Attribution** | Explain results | Returns decomposed into expected drivers, costs and noise |
| **Research Feedback** | Learn | Findings — including failures — recorded and fed into new questions |

Scaling a strategy's capital is itself a decision that goes back through Risk
Review, based on live evidence, never on a good period alone.

### 4.1 Research standards

- **Pre-registration.** Hypothesis, metric and test design are recorded before
  the test is run.
- **Research log.** Every test is recorded, including failed and abandoned
  ones. The number of variants tried is known, because it affects how
  significant a result is.
- **Bias controls.** Look-ahead bias, survivorship bias, data snooping and
  overfitting are checked explicitly.
- **Realistic costs.** Commissions, fees, taxes, spreads, slippage, market
  impact and financing are part of the model, not an afterthought.
- **Capacity.** A strategy's plausible capacity is estimated before
  deployment.
- **Reproducibility.** Any result can be regenerated from versioned code and
  versioned data.
- **Kill criteria.** Each deployed strategy has written conditions under which
  it is stopped, defined before deployment.

---

## 5. Research domains

These are **research areas**, not strategies and not claims of edge. Each is a
place where WOLVSTREET may ask questions. Which, if any, yield deployable
strategies is unknown.

| Domain | Typical questions |
|---|---|
| **Systematic strategies** | Can a rule-based approach capture a persistent, explainable effect after costs? |
| **Momentum** | Do trends persist across instruments and horizons, and when do they fail? |
| **Mean reversion** | When do prices revert, over what horizons, and what distinguishes reversion from regime change? |
| **Statistical arbitrage** | Are there stable statistical relationships between instruments, and are they tradable after costs? |
| **Volatility** | How does volatility cluster, mean-revert and respond to events? How is it priced? |
| **Market regime analysis** | Can market regimes be identified in a way that is useful for risk and strategy selection? |
| **Market microstructure** | How do order books, spreads, liquidity and order flow behave, and what does that mean for execution? |
| **Factor research** | Which cross-sectional factors are robust, and how do they interact? |
| **Portfolio construction** | How should multiple strategies be combined and sized to control risk? |
| **Execution** | How can orders be executed to reduce cost and market impact? |
| **Machine learning** | Where does ML add value beyond simpler models, and how is overfitting controlled? (Later — requires mature data and validation discipline.) |

Early research should favour simple, explainable hypotheses in liquid
instruments with modest data requirements. Complexity is added only when
simpler approaches are understood.

---

## 6. Data

Data quality is the foundation of every research result.

| Area | Scope |
|---|---|
| **Market data** | Prices, volumes, and later order-book data for the instruments under research |
| **Historical datasets** | Point-in-time correct history, including delisted instruments and corporate actions where relevant |
| **Reference data** | Instrument definitions, contract specifications, calendars, fees |
| **Feature generation** | Derived features computed reproducibly from versioned inputs |
| **Research datasets** | Curated, versioned datasets used for a specific study |
| **Data quality** | Validation, gap detection, outlier checks, reconciliation between sources |
| **Pipelines** | Automated ingestion, storage and versioning |

Rules:

- Data licences are respected; licensing constraints are checked before data
  is used or stored.
- Participant data from any WOLVSTREET product is **never** a Desk input.
- Data errors are treated as incidents: found, fixed, and assessed for impact
  on past results.

---

## 7. Technology architecture

**Maturity: Planned.** Components are listed in the order they are likely to
be needed. Build vs buy is decided per component; established vendors and open
tools are preferred wherever they are adequate.

```text
                 ┌──────────────────────┐
 Market data ───▶│   Data ingestion     │
 vendors/broker  └──────────┬───────────┘
                            ▼
                 ┌──────────────────────┐
                 │  Historical database │◀──── data quality checks
                 └──────────┬───────────┘
                            ▼
                 ┌──────────────────────┐
                 │ Research environment │  notebooks, versioned code & data
                 └──────────┬───────────┘
                            ▼
          ┌─────────────────┴─────────────────┐
          ▼                                   ▼
┌──────────────────┐               ┌──────────────────────┐
│ Backtesting      │               │ Simulation / paper   │
│ engine           │               │ trading engine       │
└────────┬─────────┘               └──────────┬───────────┘
         └──────────────┬─────────────────────┘
                        ▼
             ┌──────────────────────┐
             │ Portfolio / risk     │  limits, sizing, pre-trade checks
             │ engine               │
             └──────────┬───────────┘
                        ▼
             ┌──────────────────────┐        ┌──────────────┐
             │ Order management     │───────▶│  Execution   │──▶ Broker
             └──────────┬───────────┘        └──────┬───────┘
                        ▼                           ▼
             ┌─────────────────────────────────────────────┐
             │ Monitoring · attribution · reporting · logs │
             └─────────────────────────────────────────────┘
```

| Component | Role | First needed |
|---|---|---|
| Data ingestion | Collect and normalise market and reference data | Phase 2 |
| Historical database | Point-in-time storage for research | Phase 2 |
| Research environment | Reproducible research with versioned code and data | Phase 2 |
| Backtesting engine | Event-driven or vectorised tests with realistic cost models | Phase 2 |
| Simulation engine | Paper trading on live data | Phase 2–3 |
| Portfolio / risk engine | Sizing, limits and pre-trade risk checks | Phase 3 (before any live order) |
| Order management | Order lifecycle, state, reconciliation with the broker | Phase 3 |
| Execution | Broker connectivity; later execution algorithms | Phase 3 |
| Monitoring | Live strategy, risk and system health; alerts | Phase 3 |
| Reporting | P&L, attribution, execution quality, risk reports | Phase 3 |

Architectural rules:

- **Isolation.** Desk systems are isolated from the customer-facing product
  platform: separate deployment, credentials and data stores. A compromise of
  the website must not be able to reach trading systems.
- **Risk sits in the order path.** No order reaches a broker without passing
  the risk engine. There is no bypass.
- **Same code, research to production.** Where practical, the logic that is
  backtested is the logic that trades, to avoid divergence.
- **Everything is logged.** Orders, fills, risk decisions, manual
  interventions and configuration changes are recorded and auditable.
- **Fail safe.** On loss of data, connectivity or monitoring, systems stop
  trading rather than continue blind.

---

## 8. Risk architecture

Risk is layered. Each layer can stop trading independently of the others.

```text
Firm level        total Desk capital at risk, maximum Desk drawdown, Desk kill switch
   │
Portfolio level   gross/net exposure, concentration, correlation, volatility target
   │
Strategy level    capital allocation, drawdown limit, loss limits, kill criteria
   │
Position level    position size, per-instrument limits
   │
Order level       pre-trade checks: size, price bands, rate limits, duplicates
```

### 8.1 Limits and controls

| Control | Purpose |
|---|---|
| **Strategy limits** | Each strategy has an allocation, a maximum drawdown and daily/weekly loss limits |
| **Position limits** | Maximum size per position and per instrument |
| **Portfolio limits** | Gross and net exposure, leverage caps |
| **Exposure controls** | Limits by asset class, sector, currency and direction |
| **Concentration limits** | No single instrument, strategy or risk factor dominates |
| **Volatility controls** | Position sizing scales with volatility; exposure is reduced in extreme conditions |
| **Drawdown controls** | Pre-defined reductions at drawdown thresholds, and a hard stop at the maximum |
| **Kill switches** | Per strategy and for the whole Desk; manual and automatic; tested regularly |
| **Pre-trade checks** | Order size, price reasonableness, frequency and duplicate checks |

Limits are set in Risk Review, changed only through Risk Review, and never
changed during a trading session in response to P&L.

### 8.2 Non-market risks

| Risk | Meaning | Controls |
|---|---|---|
| **Operational risk** | Software bugs, deployment errors, connectivity failure, human error | Testing, staged deployment, reconciliation with broker records, runbooks, fail-safe defaults |
| **Model risk** | A model is wrong, overfitted or used outside its assumptions | Validation standards (§4.1), monitoring of live vs expected behaviour, kill criteria |
| **Data risk** | Bad, late, missing or biased data | Data-quality checks, multiple sources where possible, halting on data anomalies |
| **Counterparty / broker risk** | Broker failure or restrictions | Broker due diligence; capital held only where needed |
| **Liquidity risk** | Unable to exit at expected prices | Liquidity-aware sizing; avoid illiquid instruments early |
| **Security risk** | Credential or system compromise | Isolation, least privilege, secrets management, MFA |
| **Regulatory / compliance risk** | Breaching exchange, broker or legal rules | Rules confirmed before automated trading; compliance review of changes |
| **Key-person risk** | Dependence on one person | Documentation, runbooks and automated safeguards |

---

## 9. Monitoring and attribution

**Live monitoring** covers strategy state, positions, P&L, risk-limit
utilisation, execution quality, data feed health and system health, with
alerts on breaches and anomalies.

**Attribution** asks, for every strategy and period: did it behave as the
hypothesis predicted? Returns are decomposed into the intended drivers, costs,
execution slippage and unexplained residual. A strategy that makes money for
reasons other than its hypothesis is treated as a problem to investigate, not
a success.

**Research-to-production monitoring** compares live behaviour with backtest and
paper-trading expectations, and flags divergence (decay, crowding, regime
change, implementation error).

Standard metrics include return, volatility, drawdown, risk-adjusted return,
turnover, costs, hit rate, exposure and limit utilisation. Desk metrics are
internal. They are never used in marketing.

---

## 10. Governance

At Desk 1.0, one person may perform several roles. The roles should still be
distinguished, documented and, as soon as the team allows, separated.

| Role | Responsibility |
|---|---|
| Researcher | Proposes and tests hypotheses |
| Risk reviewer | Approves limits and deployment; can stop any strategy |
| Operator | Runs and monitors live systems |
| Capital allocator | Decides Desk capital and per-strategy allocations |

Governance records:

- a **strategy register** (stage, owner, limits, status);
- a **research log** (§4.1);
- a **decision log** for deployments, allocation changes, limit changes and
  manual interventions;
- **incident reports** for every limit breach, operational failure or data
  error.

A principle that holds from the start: **the person who wants a strategy to
trade should not be the only one who decides that it may.** Until a second
person exists, this is approximated by written criteria set in advance and a
cooling-off period between research completion and deployment.

---

## 11. Desk maturity model

### Desk 1.0 — Systematic Proprietary Trading (Planned)

- **Capital:** small-scale internal WOLVSTREET capital, with a defined maximum
  loss the institution can absorb.
- **Focus:** data, research, backtesting, a small number of simple systematic
  strategies, risk management, automated or semi-automated execution,
  performance attribution.
- **Goal:** demonstrate that WOLVSTREET can build **repeatable, testable
  trading systems** and operate them within limits. The goal is process
  evidence, not profit targets.
- **Entry requires:** legal entity and account structure; broker access;
  research infrastructure (Roadmap Phase 2); a risk engine in the order path;
  written limits and kill criteria; regulatory and tax advice.
- **Must not attempt:** leverage beyond conservative limits, illiquid
  instruments, complex derivatives strategies before the basics are proven,
  low-latency trading, external capital.

### Desk 2.0 — Quantitative Trading Operation (Long-term)

- dedicated quantitative research and quantitative development roles;
- multiple strategies across instruments and horizons;
- portfolio construction across strategies;
- institutional-quality datasets;
- systematic execution and transaction-cost analysis;
- ML research on mature data;
- stronger infrastructure, redundancy and security;
- formal separation of research, risk and operations.

**Entry requires:** a Desk 1.0 record of operating within limits over a
meaningful period, reliable infrastructure, and people.

### Desk 3.0 — Advanced Quant / Market-Making Direction (Exploratory)

A long-term possibility, **not** a current capability or commitment:

- exchange connectivity and, potentially, exchange membership;
- low-latency infrastructure;
- sophisticated pricing models;
- market making;
- options, futures, FX and digital assets;
- cross-market strategies;
- advanced execution.

This stage would require substantial capital, specialised talent, regulatory
permissions and infrastructure that WOLVSTREET does not have. WOLVSTREET
should not attempt HFT or market making until Desk 2.0 is established and the
economics are understood.

---

## 12. Relationship with Lab, Academy and Intelligence

| Relationship | What it is | What it is not |
|---|---|---|
| **Lab → Desk** | Lab develops knowledge, research habits and, potentially, talent | A hiring pipeline built into the product; an evaluation; a route to capital |
| **Desk → Lab / Academy** | Desk's culture and methods (hypotheses, risk-first thinking, journaling, attribution) inform what is taught, in general form | Strategies, positions, live views or signals |
| **Intelligence ↔ Desk** | Intelligence supports Desk research and decision infrastructure; Desk is its first and most demanding user and a source of data and feedback | Autonomous trading authority outside Desk risk controls |
| **Participant data → Desk** | None | Any use of Lab journals, simulations or participant activity as a trading input |

Summary:

- **Lab** develops knowledge and potentially talent.
- **Desk** deploys proprietary research and capital.
- **WOLVS Intelligence** supports research and decision infrastructure.

Any hiring from people who developed through WOLVSTREET products happens
through a normal employment process open to anyone; product records are not
hiring inputs.

---

## 13. Legal and regulatory considerations (high level)

This section identifies questions. It does not answer them, and nothing here
is legal advice.

- **Entity:** which legal entity holds Desk capital and trades, and how it is
  separated from product businesses.
- **Trading access:** broker relationships and account types; whether and when
  any exchange membership would ever be relevant (Desk 3.0 only).
- **Algorithmic trading rules:** exchanges, brokers and regulators may impose
  rules on automated or API-based trading. These must be confirmed with the
  broker and counsel before automated execution.
- **Tax treatment** of trading activity.
- **Conflicts of interest:** the separation between education products and
  proprietary trading must be clear and documented (§12).
- **External capital:** accepting any outside capital would likely make Desk
  a regulated activity (fund or portfolio management). It is out of scope.
- **Jurisdiction:** India is the initial operating context; trading in other
  markets raises separate questions.

---

## 14. First steps (Near-term, non-trading)

Before any capital is involved:

1. Decide the Desk 1.0 research universe (asset classes, instruments,
   horizons) — a founder decision.
2. Specify a minimal research environment: data source, storage, versioning,
   backtesting approach.
3. Write the strategy template: hypothesis, rationale, metric, falsification
   criteria, costs, capacity, limits, kill criteria.
4. Establish the research log and strategy register.
5. Obtain legal, regulatory and tax advice on the Desk structure.
6. Only then build toward paper trading and a risk engine.

---

## 15. Open decisions

| # | Decision |
|---|---|
| DK-1 | Desk 1.0 asset classes, instruments and time horizons |
| DK-2 | Legal entity and account structure for Desk capital |
| DK-3 | Initial capital allocation and maximum acceptable loss |
| DK-4 | Broker selection and data vendors |
| DK-5 | Build vs buy for backtesting and research tooling |
| DK-6 | Whether Desk infrastructure shares market-data infrastructure with Lab simulation |
| DK-7 | Paper-trading duration and evidence thresholds before small deployment |
| DK-8 | How risk review is made independent before a second person joins |
