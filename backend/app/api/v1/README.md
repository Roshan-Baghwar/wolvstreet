# API v1

This directory is the target location for versioned API modules.

The backend should retain a single shared API surface for the WOLVSTREET ecosystem, even while product domains remain distinct internally.

## Intended structure

- auth
- users
- leads
- academy
- floor
- traders
- trading accounts
- trades
- posts
- comments
- follows
- notifications
- admin

The repository currently still uses `app/api/routes/*.py` in the old structure. This folder is a future target for incremental migration.
