# WOLVSTREET Architecture

This folder captures the target product architecture for the WOLVSTREET ecosystem.

## Principle

WOLVSTREET is the parent company and ecosystem. WOLVS is the flagship digital product.

The system is designed to support:

- WOLVS — social network for traders
- WOLVS Academy — 3-month trading education
- WOLVS Floor — guided trading / trading gym
- WOLVS Desk — proprietary trading operation
- Trade N Butter — future media / culture / content layer

These are not unrelated applications. They share users, identity, and platform infrastructure.

## Initial direction

We are not building five separate backends or five separate user systems.

We are starting with:

- one shared WOLVSTREET API
- one shared identity model
- one PostgreSQL database
- a modular monolith structure that can be split later if needed

## Repository-level target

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
├── packages/
│   ├── types/
│   ├── ui/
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

## What exists today vs target

The current repository already contains working pieces for the public website and a backend that is already closer to a business system than a simple landing page.

We will preserve the current working code and migrate it incrementally toward the target structure. We do not delete working functionality in the name of architecture purity.

## Key architecture decisions

- Shared WOLVSTREET identity: one user and role model
- One backend initially: modular monolith rather than microservices
- Separate product domains internally, but one database and one auth system
- WOLVS separated conceptually as the flagship social product
- Desk kept behind internal/admin boundaries
- Trading data kept separate from social content

### UTC timestamp persistence

The released PostgreSQL schema stores application timestamps as `TIMESTAMP
WITHOUT TIME ZONE`; SQLite tests use SQLAlchemy's equivalent naive `DATETIME`.
These values represent UTC despite carrying no timezone offset. New persisted
timestamp defaults must call `app.core.time.utc_now_naive` rather than
`datetime.utcnow()` or an inline local-time expression. The helper obtains an
aware UTC instant with the supported Python API and removes the UTC marker only
to preserve the existing database and API contract. Converting persistence to
timezone-aware columns requires a separately reviewed data migration.

## Proposed migration path

1. Freeze current working code
2. Document the current architecture and product boundaries
3. Preserve public website and lead-capture flow
4. Introduce the shared identity model and role system
5. Refactor backend APIs into domain modules under `api/v1/`
6. Introduce shared packages for types and UI primitives
7. Build WOLVS app on top of shared infrastructure
8. Split internal Desk features only when it becomes necessary

This repo is currently in a safe transition state: the architecture is being clarified, not replaced destructively.
