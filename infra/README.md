# Infrastructure

This folder captures infrastructure assumptions for the target architecture.

## Current direction

Use:

- Docker for local dev parity
- PostgreSQL for the shared WOLVSTREET database
- environment-based secrets
- deployment manifests under `infra/deployment`

## Future direction

This folder is intentionally ready for:

- local dev containers
- staging and production deployment manifests
- smoke test orchestration
- service health checks

The initial implementation remains a modular monolith, not a distributed deployment topology.
