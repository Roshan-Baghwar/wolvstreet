# @wolvstreet/database

Database layer abstractions and shared persistence conventions.

This package should eventually cover:

- migration orchestration notes
- shared database conventions
- SQL model patterns
- repository helpers for transactional work

The initial architecture uses one PostgreSQL database and a modular monolith, so the DB layer is shared by default.
