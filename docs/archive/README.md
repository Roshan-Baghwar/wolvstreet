# Documentation Archive — Retired

> Status: Retired / historical
> Scope: Internal
> Last Updated: 2026-09-30
> Source of Truth: **No**

Everything in this folder describes **retired** WOLVSTREET architecture, code or
product concepts. It is kept only because current decision records cite it for
history (chiefly the
[Clean-Slate Decisions](../WOLVSTREET_PreProduction_Clean_Slate_Decisions.md)
and the product specifications' legacy-mapping sections).

```text
LEGACY / V1 ARCHITECTURE  →  RETIRED  →  NO LONGER A DESIGN INPUT

CURRENT CANONICAL IMPLEMENTATION
    ├── v2 backend (FastAPI · SQLModel · PostgreSQL · Alembic)
    └── C3 frontend foundation
```

**Rules**

1. Nothing here is a source of truth, a specification or an alternative design
   path. There is no choice between legacy and current architecture: the
   legacy architecture is retired.
2. New engineering work must not derive requirements from these documents.
   Cite one only when a specific historical reference is required, and label
   it as historical.
3. The code, schemas and frontend these documents describe have been removed.
   Git history is the record of that code.
4. The current documentation hierarchy starts at
   [WOLVSTREET_VISION.md §12](../WOLVSTREET_VISION.md#12-documentation-hierarchy).

## Contents

| Document | What it described | Replaced by |
|---|---|---|
| [WOLVSTREET_Long_Term_Ecosystem_Vision.md](WOLVSTREET_Long_Term_Ecosystem_Vision.md) | Earlier four-layer vision (Participation → Capital → Intelligence → Network) | Vision, Architecture, Strategy, Roadmap, Desk and Intelligence documents |
| [WOLVSTREET_PreProduction_Legacy_Retirement_Inventory.md](WOLVSTREET_PreProduction_Legacy_Retirement_Inventory.md) | Component map of legacy code before the clean-slate reset | Clean-Slate Decisions; Phase 2 Engineering State |
| [architecture/README.md](architecture/README.md), [architecture/target-architecture.md](architecture/target-architecture.md) | WOLVS social trading network, Trade N Butter, role-based product membership, Desk traders/payouts | WOLVSTREET_ARCHITECTURE.md; Product Architecture v2 |
| [architecture/evaluation-lifecycle-v1.md](architecture/evaluation-lifecycle-v1.md), [architecture/evaluation-lifecycle-frontend-v1.md](architecture/evaluation-lifecycle-frontend-v1.md) | Funded-trader evaluation and completion lifecycle | None — the concept is retired (Product Architecture v2 §41) |
| [legacy-evaluation-reward-archive.md](legacy-evaluation-reward-archive.md) | Evaluation, retry-fee and reward structures | None — retired |
| [academy-enrollment-lifecycle.md](academy-enrollment-lifecycle.md), [academy-billing-finance.md](academy-billing-finance.md), [academy-v1-payment-operations.md](academy-v1-payment-operations.md), [academy-v1-business-acceptance.md](academy-v1-business-acceptance.md), [academy-v1-production-readiness.md](academy-v1-production-readiness.md) | Paid three-month Academy course, enrollments, course fees, legacy admin V1 | Academy Product Specification (free, event-based Academy) |
| [admission-appointments.md](admission-appointments.md) | Lead-based admission appointments | None — retired (Clean-Slate D7/D8) |
| [consent-document-operations.md](consent-document-operations.md) | Per-enrollment consent PDF pipeline | None — retired (Clean-Slate D9) |
| [product-write-path-policy.md](product-write-path-policy.md), [backend-domain-reconciliation.md](backend-domain-reconciliation.md), [post-reconciliation-release-audit.md](post-reconciliation-release-audit.md) | Legacy backend domain rules and audits | v2 backend; Phase 2 Engineering State |
| [wolvs-lab-foundation.md](wolvs-lab-foundation.md), [wolvs-lab-membership-lifecycle.md](wolvs-lab-membership-lifecycle.md), [wolvs-lab-frontend-handoff.md](wolvs-lab-frontend-handoff.md) | Lab as "funded trader preparation / payout readiness" for Academy students | Lab Product Specification |
| [admin-ui-design-system.md](admin-ui-design-system.md) | Legacy admin console visual system | C3 frontend foundation (admin screens to be rebuilt) |
| [public-brand-pages.md](public-brand-pages.md), [public-frontend-refinement.md](public-frontend-refinement.md), [frontend/01-public-frontend-architecture-v0.1.md](frontend/01-public-frontend-architecture-v0.1.md) | Legacy public website, five-hue product colour system, pre-C3 frontend architecture | C3 frontend foundation (design direction: Frontend Design & UX Specification, applied to C3 where adopted) |

**Removed outright** (no historical value beyond Git history):
`batch-7a-test-count-reconciliation.md`, `reconciliation-roadmap-batch-6b.md`,
`academy-v1-release-repair-report.md`, `academy-v1-ux-polish-report.md`,
`public-frontend-milestone.md`.

**Moved out before archiving:** the UTC timestamp persistence rule (still
current) now lives in [database-provisioning.md](../database-provisioning.md#utc-timestamp-persistence).
