# WOLVSTREET — Product Architecture v2

> Status: Foundational
> Scope: Internal
> Last Updated: 2026-09-30
> Source of Truth: Yes — for products, user journeys, product boundaries and implementation state
> Maturity: Mixed — see §64 for current implementation state
> Canonical implementation: v2 backend + C3 frontend foundation; legacy v1 architecture retired (§42)

**Version:** 2.1 (v2.0 September 2026; v2.1 2026-09-30 — see §66)
**Purpose:** Source of truth for WOLVSTREET product architecture, user journeys, product boundaries, and future platform development.
**Derives from:** [WOLVSTREET_VISION.md](WOLVSTREET_VISION.md) and [WOLVSTREET_ARCHITECTURE.md](WOLVSTREET_ARCHITECTURE.md). Internal divisions are detailed in the [Desk Vision](desk/WOLVSTREET_DESK_VISION.md) and [Intelligence Vision](intelligence/WOLVS_INTELLIGENCE_VISION.md).

> All subsequent specifications (Academy, Lab, codebase mapping, domain model, APIs) must derive from and stay consistent with this document. Changes to product direction should be made here first, with the version number bumped.

> **Section numbers are stable.** Other documents cite this one by section
> (`v2 §30`). Sections are amended in place; new material is added from §61
> onward. v2.1 amendments are marked **(v2.1)**.

---

# 1. Executive Summary

WOLVSTREET is being designed as a **professional financial ecosystem**, not as a conventional trading academy, signal-selling business, brokerage, or social-media trading community.

The ecosystem is designed around six distinct capabilities:

| Product                | Primary Function       | Core Question                                         |
| ---------------------- | ---------------------- | ----------------------------------------------------- |
| **WOLVS Academy**      | Education              | What should I learn?                                  |
| **WOLVS Lab**          | Development            | How do I develop professional capability?             |
| **WOLVS Floor**        | Environment            | Where do I practice and work professionally?          |
| **WOLVSTREET Desk**    | Proprietary Quantitative Research & Trading (internal) | How does WOLVSTREET research markets and deploy its own capital? |
| **WOLVS Intelligence** | Intelligence Layer (internal-first) | How does WOLVSTREET turn data and research into better decisions? |
| **WOLVS Mind**         | Human Performance      | How do I sustain psychological and human performance? |

The ecosystem is intentionally designed so that each product has a distinct purpose.

**(v2.1)** Of these six, four are **public products** (Academy, Lab, Floor,
Mind) and two are **internal divisions** (Desk, Intelligence). Desk was
previously named "WOLVS Desk"; it is now "WOLVSTREET Desk" because it is a
division of the institution, not a product. The institutional layers are
defined in [WOLVSTREET_ARCHITECTURE.md](WOLVSTREET_ARCHITECTURE.md).

The central progression for the trader-development side is:

> **Academy → Lab → Floor**

The progression is not necessarily mandatory for every person.

Academy is open and educational.

Lab is structured professional development.

Floor is a professional environment for people who want deeper practical immersion.

Intelligence is not the next level of Academy/Lab/Floor. **(v2.1)** It is an internal-first intelligence layer; an external product is a possible later form, not a current plan (§31).

Desk is an internal WOLVSTREET operation: proprietary quantitative research and systematic trading with WOLVSTREET's own capital (§30).

Mind supports human performance and well-being across the ecosystem.

---

# 2. WOLVSTREET Brand Philosophy

WOLVSTREET should feel like a serious financial institution that happens to contain education, professional development, technology, research, and human-performance capabilities.

It should **not** feel like:

* a guru brand
* a Telegram signal group
* a retail trading influencer business
* a “get rich quick” operation
* a luxury lifestyle trading brand
* a conventional coaching institute
* a gamified LMS
* a brokerage
* a prop-firm marketing funnel
* a P&L screenshot marketplace

The brand should communicate:

* professionalism
* discipline
* intellectual seriousness
* transparency
* process
* risk awareness
* long-term development
* technology
* research
* institutional thinking

The fundamental philosophy is:

> **Build capability, not dependency.**

WOLVSTREET should teach people how to think about markets and financial decisions rather than making them dependent on WOLVSTREET for signals or predictions.

---

# 3. Product Hierarchy

## 3.1 WOLVSTREET

The parent organization.

WOLVSTREET owns the brand, technology, research, products, operations, and future physical infrastructure.

The parent brand should remain broader than trading education.

---

## 3.2 WOLVS Academy

### Definition

**WOLVS Academy is the open educational layer of WOLVSTREET.**

Academy provides professional financial and market education to the public.

### Business model

Academy is fundamentally **free**.

The objective is not to maximize course revenue.

Instead, Academy becomes:

* WOLVSTREET's public educational institution
* a trust-building mechanism
* a knowledge distribution engine
* a community entry point
* a talent-discovery mechanism
* a content engine
* a top-of-funnel layer for Lab
* a long-term public presence for WOLVSTREET

### Core principle

> **Education should not require someone to buy into WOLVSTREET first.**

A person should be able to discover WOLVSTREET, learn from Academy, evaluate the organization's philosophy, and decide independently whether they want deeper involvement.

---

# 4. WOLVS Academy Operating Model

Academy should be **digital-first**, not a nationwide chain of physical coaching centres.

## 4.1 Digital Academy

The primary Academy experience will be online.

Potential components:

* self-paced foundational material
* articles
* research
* educational videos
* live open sessions
* workshops
* bootcamps
* market education
* risk-management education
* trading psychology/process education
* educational resources
* public events

---

## 4.2 Academy Events

Instead of thinking in terms of traditional "classes," Academy should be organized around educational events.

### Open Sessions

Short educational sessions, typically 1–2 hours.

Examples:

* Understanding Market Structure
* Risk Management Fundamentals
* Position Sizing
* Trading Psychology
* Journal Construction
* Leverage and Margin
* Understanding Futures
* Understanding CFDs
* Introduction to Macro Markets

Frequency:

> approximately 1–2 sessions per week when operational capacity allows.

---

### Weekend Bootcamps

Two-day focused programs.

Examples:

* Risk Management Weekend
* Market Structure Weekend
* Trading Psychology Weekend
* Futures Fundamentals
* Professional Trading Process

These can be fully online or occasionally physical.

---

### Intensive Bootcamps

Five-to-seven-day educational programs.

Examples:

* Foundations of Professional Trading
* Market Analysis Intensive
* Risk & Portfolio Management Intensive
* Trading Process Development

These should be significantly deeper than ordinary public sessions.

---

### Self-Paced Academy Foundations

A permanent educational library.

Potential structure:

**Foundation → Markets → Analysis → Risk → Execution → Psychology → Professional Practice**

The self-paced material should remain available continuously.

---

# 5. Academy Physical Presence

WOLVSTREET should **not** build a traditional nationwide network of Academy classrooms.

Instead, physical locations should primarily exist as:

> **WOLVSTREET Financial Centres**

These locations can contain:

* WOLVS Lab
* WOLVS Floor
* event spaces
* meeting rooms
* research/operations
* offices
* potentially Desk operations
* corporate functions

Academy can occasionally conduct physical bootcamps and public events at these locations.

This produces a fundamentally different model:

> **Academy is digital-first. Financial Centres are professional infrastructure.**

A student in Jaipur, Kochi, Ranchi, Mumbai, Bengaluru, or elsewhere should be able to participate in Academy without requiring a local branch.

---

# 6. Academy Data Model — Conceptual

The Academy backend should eventually move away from a traditional paid-course/enrollment model.

The conceptual model becomes:

> **Events → Sessions → Registrations → Attendance → Resources → Participants**

### Core entities

**Event** — Represents a bootcamp, workshop, open session, or educational program.

**Session** — An individual live/physical session belonging to an event.

**Registration** — A person's registration for an event.

**Attendance** — Whether/how the participant attended.

**Resource** — Materials associated with the event/session.

**Participant** — The person participating in Academy.

This allows Academy to remain free while still having a structured platform.

---

# 7. Academy → Lab Funnel

Academy is not designed to pressure users into Lab.

Instead:

> **Academy creates awareness and capability.**

Some people will remain Academy participants.

Some may eventually want structured development.

Those people can enter Lab.

The transition should feel natural:

**Learn publicly → discover WOLVSTREET → develop interest → apply/enter Lab**

There should be no requirement that every Academy participant becomes a Lab member.

---

# 8. WOLVS Lab

## Definition

**WOLVS Lab is the professional trader-development platform.**

Lab is the primary paid development product.

It should not simply be:

> "Academy, but paid."

It should be fundamentally different.

Academy answers:

> "What should I know?"

Lab answers:

> **"Can I actually develop the capability to operate professionally?"**

**(v2.1) Lab as a research and practice environment.** Lab is a premium
digital environment for structured learning, deliberate practice, simulated
trading, research, strategy development, journaling, analytics, dashboards,
performance review, trading discipline and quantitative thinking. Its
long-term objective is to be substantially more sophisticated than a video
course: closer to a professional workspace in which members form hypotheses,
test them, practise decisions and review their own process — the same habits
that govern WOLVSTREET's own research (see the
[Desk Vision](desk/WOLVSTREET_DESK_VISION.md) research loop).

Lab is **not** a "funded trader preparation" product. It prepares no one for a
third-party evaluation, maps no evaluation rules, and leads to no funded
account, payout or capital allocation.

How market simulation, charting, market data and execution simulation are
built remains an engineering and product problem to be solved progressively
(§19–§25). None of it is in Lab V1.

---

# 9. Lab Business Model

Initial conceptual pricing:

> **₹4,999/month**

This is not yet a final commercial decision.

The fee is for structured development infrastructure, instruction, practice, feedback, community, simulation, and progression.

Lab does **not** sell:

* guaranteed profits
* guaranteed income
* trading signals
* guaranteed funded accounts
* funded-trader preparation, evaluations or challenges **(v2.1)**
* guaranteed payouts
* guaranteed employment
* guaranteed returns

The product sells **development**.

---

# 10. What a Lab Member Is Supposed to Become

This is the central product question.

A Lab member should not simply finish a collection of videos.

After sustained participation, the member should ideally have developed:

* market understanding
* risk-management capability
* position-sizing discipline
* market-analysis capability
* a defined trading methodology
* structured decision-making
* execution awareness
* journaling discipline
* behavioural awareness
* experience with simulated market decisions
* documented development history
* ability to evaluate their own decisions
* understanding of their own strengths and weaknesses

Therefore:

> **WOLVS Lab measures development, not consumption.**

Traditional LMS:

> Content → Completion

WOLVS Lab:

> Knowledge → Practice → Application → Measurement → Feedback → Development

This distinction is fundamental.

---

# 11. Lab Development Framework

The Lab curriculum should be organized around capabilities rather than only chapters.

### Stage 1 — Market Foundations

* financial markets
* instruments
* market participants
* price formation
* liquidity
* leverage
* margin
* basic market mechanics

### Stage 2 — Market Analysis

* market structure
* technical analysis
* macro context
* order-flow concepts where appropriate
* volatility
* regime awareness
* contextual analysis

### Stage 3 — Risk

* risk per trade
* position sizing
* stop-loss logic
* risk/reward
* drawdown
* portfolio risk
* exposure
* leverage
* correlation

### Stage 4 — Strategy Development

* hypothesis creation
* setup definition
* entry/exit rules
* invalidation
* testing
* historical analysis
* strategy documentation

### Stage 5 — Execution

* trade planning
* execution mechanics
* slippage
* order types
* timing
* execution discipline

### Stage 6 — Psychology & Process

* emotional decision-making
* discipline
* consistency
* loss handling
* overtrading
* revenge trading
* process adherence
* behavioural patterns

### Stage 7 — Professional Practice

* research
* journaling
* performance review
* risk review
* methodology refinement
* professional workflow
* continuous improvement

---

# 12. Lab Learning Loop

Every meaningful capability should follow:

> **Learn → Understand → Practice → Apply → Review → Demonstrate**

This prevents the Lab from becoming another passive video platform.

For example (position sizing):

* **Learn** — Understand position sizing.
* **Understand** — Work through examples and calculations.
* **Practice** — Complete sizing exercises.
* **Apply** — Size a simulated trade.
* **Review** — Compare the decision against the risk framework.
* **Demonstrate** — Complete an assessment or practical exercise.

---

# 13. Lab Diagnostic Assessment

A new Lab member should not necessarily start from zero.

Onboarding should include a diagnostic assessment.

Potential areas:

* market knowledge
* risk
* analysis
* execution
* psychology/process
* journaling
* strategy understanding

The purpose is not to produce a superficial "IQ-like score."

The purpose is to determine:

> **Where does this individual currently stand?**

---

# 14. Personal Development Plan

After onboarding, the Lab can generate a structured development path.

Example:

**Current strengths**

* Risk management: Strong
* Journaling: Strong

**Development areas**

* Market structure: Developing
* Strategy validation: Developing
* Execution: Needs practice

**Current focus**

> Strategy validation

**Next milestone**

> Complete historical strategy exercise set.

This becomes the individual's development roadmap.

---

# 15. Lab Dashboard

The dashboard should answer five questions immediately:

1. **Where am I?**
2. **What should I do today?**
3. **What am I currently working on?**
4. **How am I developing?**
5. **What comes next?**

Potential dashboard sections:

* current development stage
* current module
* today's tasks
* development focus
* upcoming sessions
* assignments
* practice status
* journal status
* next milestone
* cohort activity
* instructor feedback
* development profile

The dashboard should feel like a professional workspace, not a school portal.

---

# 16. Lab Product Screens

The initial product architecture should account for these screens:

1. **Dashboard** — Personal development command centre.
2. **Curriculum** — Structured development path.
3. **Lesson** — Individual learning experience.
4. **Practice** — Exercises and applied tasks.
5. **Journal** — Trading/process journal.
6. **Calendar** — Live sessions, workshops, reviews, milestones.
7. **Development** — Capability profile and progress.
8. **Market Workspace** — Chart-based market analysis environment.
9. **Simulation** — Historical and/or live simulated trading.
10. **Profile** — Personal information, preferences, account information, etc.

These screens do not all need to be built in V1.

They define the long-term product architecture.

---

# 17. Lab Cohorts

Lab can use cohorts without becoming a traditional classroom.

Example:

> **Lab Cohort 08**

A cohort might contain approximately 25–50 members.

Cohorts can share:

* curriculum
* workshops
* schedules
* group exercises
* milestones
* instructor sessions

But each member retains an individualized development path.

Therefore:

> **Cohort structure + individualized development**

rather than:

> one syllabus + everyone moves identically.

---

# 18. Lab Community

Community should be structured and professional.

Avoid creating a noisy general chat environment.

Potential spaces:

* Market Research
* Strategy Development
* Risk
* Psychology & Process
* Journal Reviews
* Questions
* Announcements

The goal is knowledge exchange rather than constant social activity.

---

# 19. Trading Experience Inside Lab

WOLVSTREET does not need to become a broker.

The objective is:

> **Give people meaningful experience making trading decisions.**

The experience should progressively move from abstract knowledge toward realistic decision-making.

---

# 20. Trading Development Progression

### Level 1 — Concept Practice

No chart required. Examples: risk calculations, position sizing, leverage scenarios, market mechanics, risk/reward calculations.

### Level 2 — Chart Exercises

The participant receives a historical chart. The future price movement is hidden. They analyze the market.

### Level 3 — Decision Simulation

The participant chooses Long, Short, or Wait / No Trade, and explains why.

### Level 4 — Trade Simulation

The participant defines entry, stop, target, position size, risk, and thesis.

### Level 5 — Paper Trading

Eventually provide real market data, virtual account, simulated orders, virtual P&L, drawdown, open risk, and trading history.

### Level 6 — Process Analytics

The system analyzes behaviour over time. Examples: risk consistency, average R, drawdown, setup performance, overtrading, rule violations, behaviour after losses, time-of-day patterns.

The objective is not simply:

> "Did you make money?"

It is:

> **"How did you make decisions?"**

---

# 21. Historical Market Simulation

A major future Lab capability.

Example: The system presents XAUUSD at a historical timestamp. Only information available at that point is visible.

The participant must decide:

* trade or no trade
* direction
* entry
* stop
* target
* risk
* reasoning

The system then advances the market. The future is revealed progressively. The participant records the reasoning.

This creates a genuine decision-making exercise.

---

# 22. WOLVS Practice Account

Future capability:

> **WOLVS Practice Account**

Example: **Virtual balance: $10,000**

It may include real market prices, simulated orders, virtual P&L, drawdown, exposure, margin, open positions, trading history, and risk analytics.

This is explicitly a **simulation environment**, not a real-money brokerage account.

Initially there is no need to connect to Exness, MetaTrader, NinjaTrader, Interactive Brokers, or other brokers.

Later, trade-history imports or APIs can be considered.

---

# 23. WOLVS Journal

The journal should eventually become a major part of the Lab.

Potential fields:

* instrument
* direction
* entry
* stop
* target
* position size
* planned risk
* thesis
* setup
* market context
* screenshot
* reasoning
* outcome
* post-trade review

Analytics can include: win rate, expectancy, average R, drawdown, setup performance, risk consistency, overtrading, rule violations, behavioural patterns.

The journal is not just a diary.

It is a **development dataset**.

---

# 24. WOLVS Review

Future analytical layer.

The platform can identify recurring process patterns.

Example:

> Planned risk: 1%
> Actual risk: >1% on multiple trades

Or:

> Higher frequency of rule violations observed after consecutive losses.

The system should surface patterns rather than tell users what trades to take.

This keeps the product focused on **process development** rather than signals.

---

# 25. Lab Development Roadmap

## V1 — Development Platform

Build: member dashboard, onboarding, diagnostic assessment, curriculum, lessons, assignments, practice exercises, journal, calendar, cohorts, instructor feedback, development profile.

Do **not** attempt to build the complete trading simulator.

## V2 — Applied Market Practice

Add: chart exercises, historical scenarios, decision exercises, structured trade planning.

## V3 — Simulation Engine

Add: virtual accounts, simulated orders, historical replay, P&L, drawdown, risk analytics.

## V4 — Live Paper Trading

Add: live market data, paper trading, real-time portfolio state, advanced analytics.

## V5 — Intelligent Development

Potential future capabilities: personalized exercises, adaptive curriculum, behavioural process analysis, AI development coach, automated review assistance, personalized development recommendations.

AI should support development rather than become a "market prediction machine."

---

# 26. WOLVS Floor

## Definition

WOLVS Floor is the **professional physical/virtual environment layer**.

Where Academy is primarily education and Lab is primarily development, Floor is about environment.

Possible positioning:

> **A professional environment for people serious about markets, research, and trading development.**

**(v2.1)** Floor is conceived primarily as a **premium physical / in-person
environment**: a structured curriculum, a professional setting, practical
market work and deeper trader development, potentially in local physical
centres (§29). Whether Floor also has a virtual form is open (§65).

The online ecosystem (Academy and Lab) should be established before any
significant physical expansion. Floor is **Planned**: nothing is implemented,
no premises exist, and the operating model is undefined.

---

# 27. Floor Business Model

Initial conceptual pricing:

> **₹9,999/month**

This is an initial strategic hypothesis, not a final price.

Floor may eventually provide:

* professional workspace
* trading desks
* high-quality market infrastructure
* research environment
* structured sessions
* professional networking
* guided market activities
* meeting rooms
* events
* collaboration
* potentially access to WOLVSTREET research/technology

Floor should not simply be:

> "Lab + chairs."

It must provide a fundamentally different value proposition.

---

# 28. Floor + Lab Relationship

Lab can be completely digital.

Floor provides an optional higher-immersion environment.

A person might therefore be:

* **Academy only**
* **Academy + Lab**
* **Lab + Floor**
* potentially **Floor member without having completed Lab**, depending on future eligibility rules.

The products should remain modular.

---

# 29. WOLVSTREET Financial Centres

Physical expansion should be driven by demand rather than vanity.

Potential future cities may include: Ranchi, Mumbai, Bengaluru, Gurugram / Delhi NCR, Hyderabad, Pune, Chennai.

These are possibilities, not immediate commitments.

A Financial Centre could combine: Floor, Lab facilities, Academy event space, offices, research, operations, meeting rooms, corporate functions, potentially Desk infrastructure.

The physical location should therefore feel like a **financial company facility**, not a coaching centre.

---

# 30. WOLVSTREET Desk

**(v2.1 — amended.)** WOLVSTREET Desk (formerly "WOLVS Desk") is
WOLVSTREET's **internal proprietary quantitative research and systematic
trading operation**, using WOLVSTREET's own capital.

> **Desk = proprietary quantitative research + systematic trading + trading
> technology + risk management.**

Desk is **not a product**. It has no customers, sells nothing, accepts no
external capital and offers no accounts, allocations, evaluations, signals or
copy-trading. It does not use participant data (Lab journals, simulations,
Academy activity) as a trading input.

Its scope, principles, research lifecycle, risk architecture and maturity
model (Desk 1.0 → 2.0 → 3.0) are defined in the
[Desk Vision](desk/WOLVSTREET_DESK_VISION.md). Nothing in Desk is implemented;
Desk 1.0 is **Planned**.

Relationship to products:

* Lab and Academy teach the same research and risk habits Desk uses, in
  general, non-proprietary form. They never disclose Desk strategies,
  positions or views.
* Desk may, in the long term, hire people who developed through WOLVSTREET
  products, through a normal employment process open to anyone. No product
  promises or implies this (§52).

The public website may retain `/desk`, and the Desk may remain visible in the navigation.

However, it should not be marketed like Academy, Lab, or Floor. Public Desk
content is limited to conduct, principles, governance and careers — never
performance, returns or capital figures.

---

# 31. WOLVS Intelligence

## Definition

WOLVS Intelligence is WOLVSTREET's long-term **internal-first intelligence
layer**: market data, quantitative research, analytics, AI/ML, research
tooling, decision support and institutional knowledge. Its first user is
WOLVSTREET itself, primarily Desk. It is **not a public product**, has no
customers, and has no public presence.

It is defined in the
[Intelligence Vision](intelligence/WOLVS_INTELLIGENCE_VISION.md), with a
maturity model from Intelligence 0 (data and dashboards) to Intelligence 4
(institutional intelligence platform). Nothing is implemented.

Any future external capability would be a **new product**: it would need its
own product decision recorded here, regulatory classification (§54) and a
specification before any work (Intelligence Vision §10).

> **Historical note (v2.0, retired).** v2.0 defined Intelligence as a separate
> premium external product for HNI/UHNI clients, family offices and investment
> professionals, with its own client roadmap (portfolio dashboard, scenario
> lab, intelligence feed, investment-committee briefs, APIs). That product
> definition is **retired** and is not a design input. The v2.0 text remains
> in Git history. Its durable principles are carried into the Intelligence
> Vision and summarised in §32–§36.

---

# 32. Intelligence Is Not "AI That Predicts Markets"

WOLVS Intelligence is not market-prediction AI, guaranteed alpha, an automated
profit engine, a stock-picking oracle or an AI trading bot. It focuses on data
integrity, research, risk, exposure, analytics and decision support, with
accountable humans — or Desk's rule-based systems inside Desk risk controls —
making decisions.

---

# 33. Intelligence Architecture

The conceptual chain (raw data → data engine → feature/factor engine →
research/risk/portfolio engines → AI-assisted reasoning → decision support →
human review / Desk controls) is defined in
[Intelligence Vision §4](intelligence/WOLVS_INTELLIGENCE_VISION.md#4-conceptual-architecture).

---

# 34. Intelligence Capability Areas

Capability areas (market, quantitative, risk and portfolio intelligence,
research infrastructure, knowledge systems, decision support) are defined in
[Intelligence Vision §5](intelligence/WOLVS_INTELLIGENCE_VISION.md#5-capability-areas).
The only product-facing use foreseen is Lab process analytics (§20 Level 6,
§24), built as a Lab feature on members' own data.

---

# 35. Intelligence Development Roadmap

Intelligence evolves through Intelligence 0–4
([Intelligence Vision §8](intelligence/WOLVS_INTELLIGENCE_VISION.md#8-maturity-model);
[Roadmap Phase 5](strategy/WOLVSTREET_LONG_TERM_ROADMAP.md#phase-5--intelligence-platform)).
The v2.0 external client roadmap is retired (§31).

---

# 36. Intelligence Data Strategy

The hard problem is not AI. It is **data normalisation, integrity,
reconciliation and trust**. Deterministic calculations, audit trails,
versioned models, permissions, isolation, explainability, reproducibility and
security come first ([Intelligence Vision §3](intelligence/WOLVS_INTELLIGENCE_VISION.md#3-philosophy)).

---

# 37. WOLVS Mind

WOLVS Mind is the trader psychology and wellbeing product: support for the
psychological side of market work — stress, discipline, loss handling,
decision fatigue, emotional resilience and performance psychology. It remains
distinct from trading education.

* **Responsible positioning.** Mind is not a medical or mental-health
  treatment service unless and until it is delivered by appropriately
  qualified and, where required, registered practitioners under a defined
  clinical operating model. WOLVSTREET does not diagnose, treat or make
  therapeutic claims. Performance psychology and clinical support are kept
  distinct, and emergency situations are referred to appropriate services.
  The operating model must be defined, with legal review, before launch.
* **Data.** Anything a person shares with Mind is the most sensitive data in
  the ecosystem. It is never shared with other products, Desk or
  Intelligence.
* **Current rule — Mind and other products.** Mind is an independent
  product. Joining Lab (or any other product) does **not** create a Mind
  relationship, entitlement or data link (Lab spec §4.1, LB-22). Lab may show
  a neutral link to Mind.
* **Open idea — complementary sessions/credits.** An initial model of a small
  number of complementary professional sessions or credits, possibly attached
  to another product such as Lab membership, is an **open product decision**
  (§65 PD-1). It is not adopted. Until it is recorded here and in the Lab
  specification, the current rule above stands.
* **Brand note.** An emerald colour was an early conceptual association for
  Mind. It is a brand note only. The C3 frontend foundation has no product
  colours (§49), and emerald is not used in the frontend unless a future
  design decision explicitly adopts it.

Mind is **Planned**. Only a public foundation page exists.

---

# 38. Cross-Product Relationship

> **Academy — Learn**
> **Lab — Develop**
> **Floor — Practice**
> **Desk — Operate**
> **Intelligence — Understand**
> **Mind — Sustain**

This is the conceptual identity of the WOLVSTREET ecosystem.

---

# 39. User Journey

A typical trader-development journey:

1. Person discovers WOLVSTREET through social media, educational content, search, Academy events, referrals, or research.
2. They enter **WOLVS Academy** and learn freely.
3. They attend open sessions, workshops, bootcamps, self-paced programs.
4. They decide they want structured development.
5. They join **WOLVS Lab**.
6. They complete onboarding, diagnostic assessment, development plan, curriculum, practice, journal, simulations, reviews.
7. They may eventually seek deeper professional immersion.
8. They join **WOLVS Floor**.
9. Potential future pathways: independent market participation, further development, research, or applying for WOLVSTREET careers through a normal hiring process (§52). No product leads to Desk capital or employment.

Not every participant must follow the entire path.

---

# 40. Academy → Lab → Floor Is Not a Funnel in the Traditional Sense

WOLVSTREET should avoid aggressive funnel psychology.

The architecture is better understood as:

> **A progression of increasing depth.**

Academy provides knowledge. Lab provides structured development. Floor provides professional environment.

The user's progression should be based on their goals, not artificial scarcity.

---

# 41. What WOLVSTREET Will Explicitly NOT Build

1. **Signal Business** — No "BUY XAUUSD NOW."
2. **Profit Guarantee Business** — No guaranteed returns or income claims.
3. **Lifestyle Marketing Brand** — Avoid supercars, rented luxury, fake P&L screenshots, money flexing, "Dubai trader" imagery as proof of success.
4. **Dependency Machine** — Users should not need WOLVSTREET to tell them what trade to take.
5. **Fake Gamification** — Avoid meaningless XP, badges, streaks, confetti, leaderboard obsession.
6. **Traditional Coaching Institute** — Academy should not become Monday–Friday classes + attendance + exams + certificate.
7. **Brokerage** — WOLVSTREET does not need to custody user funds.
8. **Prop Firm** — WOLVSTREET does not run funded-account evaluations, sell challenges, or manage simulated-account fees/milestones. **(v2.1)** This is no longer "not initially": it is a standing boundary. WOLVSTREET Desk is a proprietary operation trading WOLVSTREET's own capital, not a retail prop-firm model.
9. **TradingView Clone** — Use established charting/market-data infrastructure where appropriate rather than rebuilding an entire charting platform.
10. **AI Prediction Machine** — AI should enhance research, learning, review, and intelligence — not make unsupported market predictions.
11. **(v2.1) Asset Manager / External Capital** — No product accepts, pools or manages customer capital, and Desk trades only WOLVSTREET's own capital, unless and until the relevant legal, regulatory and business structure exists.
12. **(v2.1) Premature HFT / Market Making** — High-frequency trading and market making are an exploratory long-term direction for Desk (Desk 3.0), not a current capability or commitment.
13. **(v2.1) Crypto Company / AI Wrapper** — Blockchain research (the Future Financial Network, WINR) is exploratory, and AI is a tool inside the intelligence layer. Neither defines WOLVSTREET.

---

# 42. Product Architecture vs Current Implementation

> **Canonical implementation boundary.** WOLVSTREET's current implementation
> is based on the **v2 backend** and the **C3 frontend foundation**. Legacy v1
> architecture is historical and superseded. New engineering work must not
> derive requirements from retired v1 architecture unless a specific
> historical reference is required.

There is no choice between legacy and current implementations. The
pre-production clean-slate reset retired the legacy business system
([Clean-Slate Decisions](WOLVSTREET_PreProduction_Clean_Slate_Decisions.md)),
and the September 2026 frontend reset replaced the legacy website and admin
console with the C3 foundation. Retired documents are in
[docs/archive/](archive/README.md).

Engineering continues to follow:

> **Product architecture → domain architecture → technical architecture → implementation**

and not "existing code → add features".

---

# 43. Backend Domain Direction

The v2 backend is a modular monolith with domain-owned participation keyed to
`UserAccount`.

* **Academy (implemented):** participants, events, sessions, registrations,
  attendance (with correction audit), resources, operational reporting.
* **Lab (next):** members, onboarding, diagnostics, curriculum, modules,
  lessons, assignments, practice, assessments, journals, development profiles,
  milestones, cohorts, instructor feedback. Simulation comes later.
* **Future market/simulation domains** remain separate and modular.

> **Historical note.** The retired legacy Academy concepts (students, leads,
> products, enrollments, course finance) were removed in the clean-slate reset
> and are not a design input.

---

# 44. Architecture Principle: Do Not Build Future Complexity Early

The system should be designed so that future capabilities are possible without forcing V1 to implement them.

V1 does not need: live market data, broker integrations, virtual trading engine, advanced charting, AI coaching, institutional portfolio analytics.

But the architecture should avoid decisions that make those future capabilities impossible.

---

# 45. V1 Boundary

## Academy

public education, events, sessions, registrations, resources, participant management

## Lab

member onboarding, diagnostic, curriculum, lessons, practice, assignments, journal, calendar, cohorts, development profile, instructor feedback

## Shared Platform

Authentication, users/identity (v2 backend) and core operational infrastructure. Admin screens for V2 domains are rebuilt on the C3 frontend foundation; the legacy admin console is retired.

> **Engineering note (Phase 2, Task 10 — clarification, not a product-direction
> change).** "Leads" is not currently implemented. The legacy `Lead`
> implementation (typed by the retired product enum, with conversion into the
> retired `Student`) was removed in the pre-production clean-slate reset, with
> no compatibility layer. A future **neutral enquiry / Lead capability** remains
> an open V2 capability; its shape and schema belong to a future scoped task
> (see
> [WOLVSTREET_PreProduction_Clean_Slate_Decisions.md](WOLVSTREET_PreProduction_Clean_Slate_Decisions.md)
> D7). Until then the public site offers only a temporary email contact
> fallback.

## Do not prematurely build

trading simulation engine, broker integrations, Intelligence platform, complex Floor infrastructure, AI coaching, large-scale market-data systems

---

# 46. Engineering Sequence

**(v2.1) Completed** for Academy (specification → domain mapping → gap analysis → technical architecture → implementation). The same sequence applies to Lab and every later product:

* **Phase 1 — Product Specification:** product hierarchy, user types, journeys, screens, business rules, boundaries
* **Phase 2 — Domain Mapping:** map current backend entities, frontend routes, existing APIs, existing database models against Product Architecture v2
* **Phase 3 — Gap Analysis:** classify every existing component as Keep / Modify / Replace / Deprecate / Future
* **Phase 4 — Technical Architecture:** domain boundaries, database models, APIs, authorization, event structure, relationships, future extension points
* **Phase 5 — V1 Implementation:** only then begin engineering

---

# 47. Codex Development Principle

Because engineering resources and Codex usage are currently constrained, Codex should not be used for broad exploratory coding.

Every substantial Codex task should have:

1. clearly defined scope
2. explicit files/domains affected
3. acceptance criteria
4. tests
5. no unnecessary refactoring
6. no speculative architecture

The workflow should be:

> **Think → Specify → Inspect → Implement → Test → Review**

rather than:

> Prompt → Generate lots of code → discover architecture problems later.

---

# 48. Website Architecture

The public website should represent WOLVSTREET as an ecosystem.

Current navigation (C3 foundation):

> WOLVSTREET | Academy · Lab · Floor · Mind | Desk · About | Access

The public products form one group; Desk and About form the organisation group, so Desk is never read as a fifth product.

* **Academy** — Public education.
* **Lab** — Professional development.
* **Floor** — Professional environment.
* **Mind** — Human performance/well-being.
* **Desk** — WOLVSTREET's internal proprietary research and trading operation, presented through conduct, principles and careers only.

Intelligence has no public position. It would receive one only if a future external product were adopted (§31).

## 48.1 Public Surface, Identity and the Portal

**System-wide identity.** WOLVSTREET has one canonical identity, the
`UserAccount`, shared across the whole ecosystem. There is no AcademyAccount,
LabAccount or FloorAccount, and no product-specific login system.
Authentication is system-wide even though product participation is
domain-specific: identity ≠ product membership ≠ authorisation. Each product
owns its own relationship to the identity, with no cross-product membership
abstraction:

> `UserAccount` → `AcademyParticipant` → `AcademyRegistration`
> `UserAccount` → Lab membership · `UserAccount` → Floor access · …

**The public website is an institutional surface.** It presents WOLVSTREET,
Academy, Lab, Floor, Mind, Desk, future Intelligence/research, content, events
and institutional information. It is organisation-first, not a consumer SaaS
site. The global public navigation is **not** designed around a persistent
`Sign Up | Log In` call to action. This is a product/UX decision, not an
authentication limitation.

**Authentication is contextual and intent-driven.** A visitor authenticates
when they attempt an action that actually requires identity:

* **Academy:** `Register for Event` → `Continue with WOLVSTREET` → existing
  user `Sign In` / new user `Create WOLVSTREET ID` (the term was `Create
  WOLVSTREET Account` until Issue #106) → email verification → continue the
  Academy registration.
* **Lab:** `Apply to Lab` → authentication or account creation as part of the
  application.
* **Floor:** `Access Floor` → authentication.
* **Mind:** where identity is needed, `Manage / Book` → authentication.

> **Amendment (Issue #106, 2026-10-12).** Contextual, intent-driven
> authentication stays as described above, but it is no longer the only way
> to get an identity. Roshan reversed FQ-20: a person may also create one
> global **WOLVSTREET ID** on its own, from the application host's Access
> screen, without an event or environment. The ID establishes identity only:
> it grants no participation, and each environment keeps its own
> participation rules. The public navigation is unchanged (a quiet "Access"
> link, no persistent `Sign Up | Log In` pair). See the
> [Frontend Design & UX Specification](frontend/02-wolvstreet-frontend-design-and-ux-architecture-v1.md)
> §12.4 and the [Phase 2 Engineering State](WOLVSTREET_Phase2_Engineering_State.md).

So the intended shape is `Academy → Register for Event → Authentication` (and
likewise Lab → Apply, Floor → Access), not `Homepage → Sign Up / Log In`. The
Academy event-registration journey and the Access screen (sign-in and
standalone WOLVSTREET ID creation) are implemented (Issue #106; see the
[Phase 2 Engineering State](WOLVSTREET_Phase2_Engineering_State.md)). The
signed-in dashboard and the Lab, Floor and Mind participation screens remain
separately scoped frontend work.

**Identity acquisition is a platform capability, not a signup website.**
WOLVSTREET provides system-wide identity acquisition for authenticated product
workflows. The identity endpoint that creates an account (`POST /auth/register`)
means "the platform can acquire a new WOLVSTREET identity when a product
workflow needs one". It does **not** mean the homepage exposes a Sign Up
button. Academy registration is its first consumer; Lab application, Floor
access and future workflows can use the same capability. The account always
belongs to WOLVSTREET, never to the product that prompted its creation.

**Public website vs. authenticated Portal.** Alongside the public website,
WOLVSTREET will have an authenticated **Portal**: the private, persistent user
environment. It will eventually hold the account/profile, Academy
registrations and participant experience, the Lab dashboard and development
state, Floor access, the Mind relationship and future product experiences.
**[open]** The Portal's URL, domain or path (for example `/portal`,
`portal.wolvstreet.com` or another host) is not decided.

---

# 49. Visual Product Philosophy

**The C3 frontend foundation is the canonical visual system**
([C3 foundation](frontend/02-c3-frontend-foundation.md)):

* bone and ink palette; ultramarine reserved for interaction and state;
* Archivo as the single typeface, with width carrying hierarchy;
* **no product colours** — products are distinguished by name, structure and
  composition, not hue;
* no shadows, radii or gradients; one-time reveals as the only motion.

The principles are: restrained, institutional, professional, modern,
typography-led, geometric, clean. Avoid gradients, glassmorphism, neon,
gimmick animation, stock-photo traders, luxury imagery and gamified UI.
Serious financial and technology institutions set the quality bar; their
branding and interfaces are not copied.

The visual system changes only through a deliberate design decision recorded
in the frontend documentation.

> **Historical note (retired).** v2.0 specified a dark theme with Inter and
> DM Sans, and the legacy site used a five-hue product colour system (Academy
> amber, Lab violet, Floor cyan, Mind emerald, Desk amber). Both are retired
> and must not be reintroduced.

---

# 50. Dynamic vs Static Website Philosophy

The website should eventually become more dynamic, but **not more gimmicky**.

Good motion: subtle data movement, chart transitions, section reveals, live system states, intelligent hover states, dashboard previews, market-information visualization.

Bad motion: excessive parallax, spinning graphics, constant animations, flashy gradients, cursor gimmicks, animations whose only purpose is "wow".

> **Dynamic like a serious financial technology company, not dynamic like a marketing template.**

---

# 51. WOLVSTREET Content Strategy

Academy becomes an important content engine.

* **Market Education** — market mechanics, instruments, liquidity, leverage
* **Risk** — position sizing, drawdown, portfolio risk, risk psychology
* **Research** — market structure, macro themes, case studies, historical analysis
* **Process** — journaling, review, strategy development, discipline
* **Professional Development** — trader development, research skills, financial careers, professional workflows

The content should build intellectual authority rather than chase viral trading content.

---

# 52. Long-Term Talent Ecosystem

Academy can eventually become a talent-discovery layer.

A participant may develop through **Academy → Lab → Floor** and eventually discover opportunities in research, operations, engineering, education, market analysis, Desk, Intelligence, WOLVSTREET careers.

WOLVSTREET is not simply selling education. It is developing people and discovering talent.

**(v2.1)** The long-term internal talent pipeline is described in
[WOLVSTREET_ARCHITECTURE.md §6.4](WOLVSTREET_ARCHITECTURE.md#64-talent-flow):
Academy → Lab → Floor → research/practice → talent identification →
trader / quant / engineer → WOLVSTREET Desk. It is **not** a promise of
employment, capital allocation or a funded account; product records are not
hiring or eligibility inputs (Lab spec LB-22); and hiring is a separate process
open to anyone.

---

# 53. Institutional Trust Model

Trust should be built through: transparent curriculum, realistic expectations, no guaranteed returns, clear pricing, documented processes, professional instructors, real infrastructure, rigorous practice, transparent methodology, responsible communication, strong technology, data security, operational discipline.

The product should demonstrate professionalism rather than repeatedly claiming "We are professional."

---

# 54. Regulatory and Compliance Boundary

As WOLVSTREET develops, different activities may create different regulatory requirements.

Every future product should be classified separately before launch.

Particular attention will be required if WOLVSTREET moves into: investment advice, portfolio management, securities execution, custody, client money, research recommendations, regulated financial services.

Education and development products should remain clearly separated from regulated financial activities where required.

Compliance should be treated as a product architecture concern, not something added at the end.

---

# 55. Core Product Metrics

WOLVSTREET should avoid vanity metrics.

* **Academy:** active participants, session attendance, educational engagement, returning participants, completion of meaningful learning paths
* **Lab:** capability development, practice completion, assessment performance, journal consistency, process adherence, development milestones, retention, instructor feedback
* **Floor:** utilization, member retention, workspace usage, professional activity
* **Intelligence (internal):** data integrity, research throughput, reproducibility, decision-support usage by Desk

The important Lab question is:

> **Are people actually developing?**

Not:

> **How many videos did they watch?**

---

# 56. Core Architectural Principle

> **Do not optimize for consumption. Optimize for capability.**

Academy provides knowledge. Lab converts knowledge into capability. Floor provides environment. Desk applies professional market operations. Intelligence converts financial data into understanding. Mind supports sustainable human performance.

---

# 57. Final Product Model

**WOLVSTREET**

* → **Academy** — Learn.
* → **Lab** — Develop.
* → **Floor** — Practice.
* → **Desk** — Operate.
* → **Intelligence** — Understand.
* → **Mind** — Sustain.

This is not six disconnected products. It is one broader institutional ecosystem with distinct layers.

**(v2.1)** Precisely: four public products (Academy, Lab, Floor, Mind) and two internal divisions (Desk, Intelligence).

---

# 58. Immediate Next Steps

No major coding should begin immediately. The next work should be architectural.

1. **Finalize this document as the source of truth.** ✅ (Saved to project, September 2026)
2. Create a detailed **WOLVS Academy Product Specification** — public website, Academy dashboard, events, bootcamps, registrations, sessions, resources, participant profiles, admin operations. ✅
3. Create **WOLVS Lab Product Specification** covering every screen and user action. ✅
4. Map the current codebase against the new architecture. Classify existing components: Keep / Modify / Replace / Deprecate / Future. ✅ (legacy retired in the clean-slate reset)
5. Design the V1 database/domain model. ✅ Academy · ☐ Lab
6. Define V1 APIs and authorization boundaries. ✅ Academy · ☐ Lab
7. Only then begin implementation. ✅ Academy backend · ☐ Lab

**(v2.1)** The current state and the next steps are recorded in §64 and in the
[Phase 2 Engineering State](WOLVSTREET_Phase2_Engineering_State.md).

---

# 59. The Defining Question

Before building WOLVS Lab, we must always return to this question:

> **What exactly is a WOLVS Lab member supposed to become after 3, 6, or 12 months?**

If the answer is:

> "Someone who completed our curriculum."

then WOLVSTREET is building an LMS.

If the answer is:

> "Someone who has developed market understanding, risk discipline, analytical capability, a documented methodology, structured decision-making, practical simulation experience, a journal, behavioural awareness, and an ability to evaluate their own process."

then WOLVSTREET is building something fundamentally different.

That difference should guide every subsequent product and engineering decision.

---

# 60. Product Architecture v2 — One-Line Definition

> **WOLVSTREET is a professional financial ecosystem that educates people openly, develops market capability systematically, provides professional environments for practice, operates its own market and research functions, delivers financial intelligence, and supports the human performance required to sustain that journey.**

**(v2.1)** Refined: *WOLVSTREET is a professional financial ecosystem that
educates people openly, develops market capability systematically, provides
professional environments for practice, supports the human performance that
market work requires, and — internally — researches markets and deploys its
own capital systematically, building the intelligence that supports it.*

---

# 61. (v2.1) Public Products vs Internal Divisions

| | Academy | Lab | Floor | Mind | Desk | Intelligence |
|---|---|---|---|---|---|---|
| **Type** | Public product | Public product | Public product | Public product | Internal division | Internal-first layer |
| **Customers** | Participants | Members | Members | Clients (model open) | None | None (external form deferred) |
| **Commercial form** | Free | Paid subscription | Paid (premium) | Open | — | — |
| **Public presence** | Full | Full | Planned | Foundation page | Conduct, principles, careers only | None until it is a product |
| **Maturity** | Current (backend) | Near-term | Planned | Planned | Planned (Desk 1.0) | Planned (Intelligence 0–1) |
| **Owns customer data** | Yes, its own | Yes, its own | Yes, its own | Yes, its own, most sensitive | No | No |

Rules:

1. A public product owns its participation records, keyed to `UserAccount`.
   There is no cross-product membership abstraction (§48.1).
2. Internal divisions have no customers and no customer data. They must not
   read product data (see [WOLVSTREET_ARCHITECTURE.md §6.1](WOLVSTREET_ARCHITECTURE.md#61-information-and-data-flow)).
3. An internal capability becomes public only by being adopted here as a
   product, classified under §54 and specified.

---

# 62. (v2.1) Pricing Philosophy

1. **Education is free.** Academy never charges for learning. Its value to
   WOLVSTREET is trust, reach and knowledge, not revenue.
2. **Fees buy infrastructure and development, never outcomes.** Lab and Floor
   fees pay for structured development, practice and simulation
   infrastructure, instruction, review and environment. No fee buys capital,
   a funded account, signals, payouts, returns or employment.
3. **Prices are hypotheses.** Lab ₹4,999/month (§9) and Floor ₹9,999/month
   (§27) are working hypotheses, not decisions, and must not be hard-coded into
   domain rules or schemas.
4. **Price reflects depth.** Academy (free) → Lab (digital, premium) → Floor
   (physical, higher premium) follows increasing depth and cost to deliver.
5. **No artificial scarcity or pressure.** No countdown timers, fake seat
   limits, "last chance" pricing or upsell funnels.
6. **Transparent terms.** Clear pricing, cancellation and refund terms are part
   of the institutional trust model (§53). The billing, tax and refund model is
   open (Lab LOQ-1).
7. **Mind pricing is undecided.** The initial concept is complementary
   sessions/credits attached to other products; whether Mind is ever sold
   standalone is open.

---

# 63. (v2.1) Acquisition

Acquisition follows the brand, not the other way round.

* **Primary channel: Academy.** Free bootcamps, open sessions, workshops,
  events and educational content are how people discover WOLVSTREET and judge
  its seriousness. Academy registrations are the first identity-acquisition
  workflow (§48.1).
* **Content as authority.** Research-grade educational content (§51) builds
  credibility; it does not chase viral trading content.
* **Progression by choice.** People move to Lab or Floor because they want
  depth, not because they were pushed (§7, §40). There is no aggressive funnel
  psychology.
* **Contextual identity.** ~~Accounts are created when an action needs one
  (`Register for Event`, `Apply to Lab`, `Access Floor`), not through a global
  Sign Up button (§48.1).~~ *Superseded in part (Issue #106, 2026-10-12, FQ-20
  reversed):* identities are still created in context when an action needs
  one, and may also be created on their own as one global WOLVSTREET ID from
  the Access screen. There is still no global Sign Up funnel, and an ID
  grants no participation (§48.1 amendment).
* **What acquisition never uses:** profit screenshots, income claims, lifestyle
  imagery, paid "challenge" hooks, Desk performance, or implied access to
  capital or employment.
* **Open:** whether a neutral enquiry / lead capability is needed (Clean-Slate
  D7); the Lab admission model (Lab LOQ-8); referral mechanisms.

---

# 64. (v2.1) Current Implementation State

As of 2026-09-30; the Identity and Academy public experience rows were updated on 2026-10-14 (Issue #145). The authoritative engineering record is the
[Phase 2 Engineering State](WOLVSTREET_Phase2_Engineering_State.md).

| Area | State | Notes |
|---|---|---|
| Backend platform | **Current** | FastAPI, SQLModel, PostgreSQL, Alembic; modular monolith; fresh V2 migration baseline after the pre-production clean-slate reset |
| Identity | **Current** | `UserAccount`, platform roles, server-side cookie sessions (no JWT), registration with consent and credential-bound email verification, resend verification, login and per-flow throttling, password change and password reset (backend and pages), ADMIN suspend and restore; the security-email worker runs without a production vendor adapter, so no email is delivered outside development and test (D-22 **deferred**) |
| Academy backend | **Current** | Events, sessions, registrations (capacity, waitlist), attendance with correction audit, resources, operational reporting; public, participant and admin APIs |
| Academy public experience | **Current (partial)** | Public `/academy` and event pages, the registration flow at `/my-academy/register/:slug`, upcoming registrations on `/account`, and the admin console for events, sessions, the lifecycle and a read-only roster are built. Registration is closed in production until an OQ-4 policy version is published; self-service launch also waits on production email delivery (D-22) |
| Public website | **Current (foundation)** | React + Vite on the C3 foundation: home, Academy, Lab, Floor, Mind, Desk, About, Access pages with working copy (not approved public copy) |
| Portal | **Planned** | Location undecided |
| Lab | **Near-term** | Fully specified ([Lab spec](WOLVS_Lab_Product_Specification.md)); no domain implemented; billing model open |
| Floor | **Planned** | Concept only |
| Mind | **Planned** | Concept and foundation page only |
| Payments | **Not implemented** | Legacy integration retired; provider selection follows the billing model |
| Desk | **Planned** | No systems, strategies, capital or track record in scope of the repository |
| Intelligence | **Planned** | Nothing implemented |
| Future Financial Network / WINR | **Exploratory** | Research question only |
| Legacy v1 architecture (backend, frontend, product model) | **Retired** | Removed from code; documents archived in [docs/archive/](archive/README.md); not a design input |
| Engineering gates | **Current** | Backend tests, frontend tests, lint, build and PostgreSQL migration checks; `main` stable, `dev` integration, task branches, PR → `dev` |

---

# 65. (v2.1) Open Decisions and Deferred Concepts

**Open product decisions (founder / product):**

| # | Decision | Notes |
|---|---|---|
| PD-1 | Mind operating model: practitioners, clinical boundary, delivery, pricing — and whether complementary sessions/credits are attached to another product such as Lab. **Current rule until decided: joining Lab creates no Mind relationship** (Lab spec §4.1, LB-22) | §37; legal review required |
| PD-2 | *(Resolved in v2.1.)* Visual identity follows C3: no product colours. Mind's emerald is a conceptual brand note only and is not used in the frontend unless a future design decision adopts it | §37, §49 |
| PD-3 | Whether Floor has a virtual form alongside the physical one | §26 |
| PD-4 | Floor eligibility (e.g. whether Lab is expected first) | §28 |
| PD-5 | Lab billing, admission and terms | Lab LOQ-1, LOQ-2, LOQ-8 |
| PD-6 | Lab positioning copy approval (replacing legacy "funded trader preparation" copy) | Lab LOQ-28 |
| PD-7 | Whether Intelligence ever becomes an external product, and for whom | §31 |
| PD-8 | Portal location | §48.1 |

**Deferred concepts** (intentionally not being built now):

* trading simulation engine, historical replay, paper trading and live market
  data (Lab V2+, §25);
* the WOLVS Practice Account (§22) and WOLVS Review analytics (§24);
* AI development coaching (Lab V5);
* WOLVSTREET Financial Centres and physical Floor infrastructure (§29);
* the external Intelligence product and its roadmap (§31–§36);
* broker integrations and trade-history imports;
* any Desk-related product surface (there is none, and none is planned);
* Future Financial Network, WINR and any blockchain component.

---

# 66. (v2.1) Change Log and Related Documents

**Amendment (2026-10-12, Issue #106)** — FQ-20 reversed: standalone
WOLVSTREET ID creation alongside contextual acquisition (§48.1 amendment,
§63); "WOLVSTREET ID" as the user-facing term. No other section changed; §64
remains as of 2026-09-30 (the Phase 2 Engineering State is the current
implementation record).

**v2.1 (2026-09-30)** — aligned with the foundational documentation set:

* Desk renamed WOLVSTREET Desk and defined as proprietary quantitative
  research and systematic trading (§1, §30).
* Intelligence redefined as an internal-first intelligence layer; the external
  premium product becomes a deferred possible form (§1, §31).
* Lab explicitly framed as a research, practice and simulation environment,
  not funded-trader preparation (§8, §9).
* Floor framed as primarily physical / in-person; online first (§26).
* Mind rewritten: responsible positioning, current rule (no automatic Lab → Mind relationship), complementary-credits idea as an open decision, emerald as a brand note only (§37, §65).
* Prop-firm boundary made standing; new boundaries on external capital,
  premature HFT/market making, and crypto/AI identity (§41).
* C3 frontend foundation made the canonical visual system; the v2.0 dark/Inter/DM Sans direction and the five-hue product colours retired (§49).
* Canonical implementation boundary added: v2 backend + C3 frontend; legacy v1 architecture retired (§42). Legacy backend concepts removed from §43; navigation updated to C3 (§48).
* Intelligence external-product definition and client roadmap retired; §32–§36 condensed to pointers to the Intelligence Vision (§31–§36).
* Legacy documents moved to `docs/archive/`.
* Talent pipeline qualified (§52).
* New §61–§66: public vs internal, pricing, acquisition, implementation state,
  open decisions, change log.
* File renamed from `WOLVSTREET_Product_Architecture_v2.md` to
  `WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md`.

**v2.0 (September 2026)** — original Product Architecture v2.

**Related documents**

* Above this document: [WOLVSTREET_VISION.md](WOLVSTREET_VISION.md),
  [WOLVSTREET_ARCHITECTURE.md](WOLVSTREET_ARCHITECTURE.md).
* Alongside: [Global Strategy](strategy/WOLVSTREET_GLOBAL_STRATEGY.md),
  [Long-Term Roadmap](strategy/WOLVSTREET_LONG_TERM_ROADMAP.md),
  [Desk Vision](desk/WOLVSTREET_DESK_VISION.md),
  [Intelligence Vision](intelligence/WOLVS_INTELLIGENCE_VISION.md).
* Below: [Academy spec](WOLVS_Academy_Product_Specification.md),
  [Lab spec](WOLVS_Lab_Product_Specification.md).
* Retired: [docs/archive/](archive/README.md), including the
  [Long-Term Ecosystem Vision](archive/WOLVSTREET_Long_Term_Ecosystem_Vision.md). Its rule still holds in a new form: long-term and
  exploratory material creates no implementation scope until adopted here.
