# Future public application boundary

The public website currently runs in the main [frontend](../../frontend/README.md), alongside the existing protected admin application, using one React root and router.

Start `npm run dev` from `frontend/` and open http://localhost:5174/. See the frontend README for the complete public route list. This directory is an architecture placeholder, not another application or development server.

Any future extraction into `apps/web` should follow the incremental [target architecture](../../docs/architecture/target-architecture.md) and preserve the working public routes, lead flow, and shared identity.
