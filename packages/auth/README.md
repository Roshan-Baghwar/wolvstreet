# @wolvstreet/auth

Shared authentication helpers and identity abstractions.

This package should eventually own:

- session-aware request helpers (Layer 1 browser authentication is a server-side cookie session; there are no JWTs, D-04, D-43)
- auth strategies
- role checks
- common identity contracts used across apps

The goal is to avoid duplicating auth logic across each product surface.
