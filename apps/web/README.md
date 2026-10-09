# Future public application boundary

The public website currently runs in the main [frontend](../../frontend/README.md), the C3 foundation: one React root and router, with public pages only. The legacy admin application was removed in the September 2026 frontend reset and is not part of v2.

Start `npm run dev` from `frontend/` and open http://localhost:5174/. See the frontend README for the complete public route list. This directory is an architecture placeholder, not another application or development server.

Any future extraction into `apps/web` follows the host topology of the [Layer 1 Authentication & Identity Architecture](../../docs/WOLVSTREET_Layer1_Authentication_Identity_Architecture.md) §3.2: the public build serves `www.wolvstreet.com`, which never holds or reads authentication state, and links to the authenticated application on `app.wolvstreet.com`.
