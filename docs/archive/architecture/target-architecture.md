> **RETIRED — HISTORICAL RECORD ONLY. NOT A SOURCE OF TRUTH. NOT A DESIGN INPUT.**
> This document describes retired legacy architecture, code or product concepts.
> WOLVSTREET's current implementation is the v2 backend and the C3 frontend foundation.
> Do not derive requirements from this document. See [the archive index](../README.md)
> and [the current documentation hierarchy](../../WOLVSTREET_VISION.md#12-documentation-hierarchy).

# Target architecture for the WOLVSTREET ecosystem

> **Superseded (2026-09-30).** This describes a retired product model and
> domain design (WOLVS social network, Trade N Butter, role-based product
> membership such as `ACADEMY_STUDENT`, and a Desk with traders, capital
> allocations and payouts). Do not use it for new work. See
> [WOLVSTREET_ARCHITECTURE.md](../../WOLVSTREET_ARCHITECTURE.md),
> [Product Architecture v2](../../WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md) and the
> [Desk Vision](../../desk/WOLVSTREET_DESK_VISION.md). Only the modular-monolith
> principle remains valid.

## Product model

WOLVSTREET is the company and ecosystem.

The architecture supports:

- WOLVS — social trading network
- WOLVS Academy — education registry and program management
- WOLVS Floor — guided trading and gym experience
- WOLVS Desk — internal proprietary trading operations
- Trade N Butter — future media/culture business line

## Architectural principle

Use a modular monolith first.

Do not create separate services, databases or auth systems for each product at this stage.

Instead:

- one shared backend
- one shared identity system
- one PostgreSQL database
- domain boundaries expressed in API and model organization
- extraction later only when there is a real scaling problem

## Repository structure

```text
wolvstreet/
├── apps/
│   ├── web/
│   ├── wolvs/
│   ├── academy/
│   ├── floor/
│   └── admin/
├── backend/
│   └── app/
│       ├── api/
│       │   └── v1/
│       ├── core/
│       ├── models/
│       ├── schemas/
│       ├── services/
│       ├── repositories/
│       └── main.py
├── packages/
│   ├── ui/
│   ├── types/
│   ├── auth/
│   ├── database/
│   └── config/
├── docs/
│   └── architecture/
├── infra/
│   ├── docker/
│   └── deployment/
├── README.md
├── .env.example
├── docker-compose.yml
└── .gitignore
```

## Initial product scope still to implement

The architecture should be ready for future growth, but it should not force empty applications to exist just for naming symmetry.

Right now, the reasonable starting products to scaffold are:

- `apps/web` — WOLVSTREET public website
- `apps/wolvs` — WOLVS social trading app
- `backend` — shared WOLVSTREET API
- `packages/types` — shared domain types
- `packages/ui` — common UI primitives

The `academy`, `floor`, and `admin` app shells can be added later as product work expands.

## Identity and roles

One user identity must serve the whole ecosystem.

Example roles:

- USER
- TRADER
- ACADEMY_STUDENT
- FLOOR_MEMBER
- MENTOR
- DESK_TRADER
- ADMIN
- SUPER_ADMIN

A user should be able to hold multiple roles and transition through the ecosystem without creating duplicate accounts.

## Domain separation

### WOLVS social domain

Core entities:

- TraderProfile
- TradingAccount
- Trade
- Post
- Comment
- Follow
- Strategy
- PerformanceSnapshot
- Notification

### Academy domain

Core entities:

- Lead
- Application
- Enrollment
- Cohort
- Course
- Lesson
- Progress

### Floor domain

Core entities:

- FloorMembership
- MembershipPlan
- Session
- RiskProfile
- TradingReview

### Desk domain

Internal domain only:

- DeskTrader
- DeskAccount
- RiskLimit
- CapitalAllocation
- InternalPosition
- Payout
- DeskPerformance

Desk data should not be exposed through public WOLVS APIs.

## Trading vs social distinction

The system must distinguish social content from canonical trading data.

Canonical rule:

- `Trade` is the source of truth for trading activity
- `Post` may reference a trade, but it is never the canonical record of the trade

This supports future verified performance and social discovery.

## API structure

Route modules should be separated by domain but remain under one versioned API.

Example:

- `/api/v1/auth`
- `/api/v1/users`
- `/api/v1/leads`
- `/api/v1/academy`
- `/api/v1/floor`
- `/api/v1/traders`
- `/api/v1/trading-accounts`
- `/api/v1/trades`
- `/api/v1/posts`
- `/api/v1/comments`
- `/api/v1/follows`
- `/api/v1/notifications`
- `/api/v1/admin`

## Data foundation

Use:

- PostgreSQL
- SQLModel or SQLAlchemy models
- Alembic migrations
- foreign keys and normalized relationships

Do not duplicate user tables across products.

## Implementation priority

1. Preserve existing website and lead flow
2. Establish shared user and role identity
3. Refactor backend into domain modules
4. Add shared types and UI primitives
5. Build WOLVS social app on top of shared identity and user model
6. Add trading account and trade infrastructure
7. Add verified performance
8. Expand Academy / Floor tooling
9. Build internal Desk tooling later

## Refactoring rule

This is a refactor, not a destructive rewrite.

Before changing production code:

- inspect current functionality
- preserve working APIs where practical
- add migrations before schema changes
- move code incrementally
- validate after each meaningful change
- document architecture decisions in this folder
