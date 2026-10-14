# WOLVSTREET

WOLVSTREET is a founder-led project building toward a financial technology, research and proprietary trading institution. Its public products are WOLVS Academy (free education), WOLVS Lab (a premium development, practice and research environment), WOLVS Floor (a planned in-person environment) and WOLVS Mind (planned trader psychology and wellbeing). WOLVSTREET Desk (proprietary quantitative research and trading) and WOLVS Intelligence are internal and not implemented. See the [Vision](docs/WOLVSTREET_VISION.md).

The `frontend/` application is the WOLVSTREET website, rebuilt on the C3 visual foundation. Start it normally and open **http://localhost:5174/**. No separate static website or second frontend server is needed.

## Current structure

```text
frontend/       React + Vite: the WOLVSTREET website (C3 foundation)
backend/        Shared FastAPI service, models, migrations, tests
apps/           Future application boundaries; not separate runnable frontends
packages/       Future shared package boundaries
infra/          Local PostgreSQL compose configuration
docs/           Architecture, operations, and verification reports
```

The architecture remains a modular monolith: one shared backend and identity system. Future application boundaries do not change the current two-server development workflow.

## Documentation

The foundational source of truth, from highest to lowest:

- [Vision](docs/WOLVSTREET_VISION.md) — why WOLVSTREET exists
- [Architecture](docs/WOLVSTREET_ARCHITECTURE.md) — what WOLVSTREET is: layers, divisions, flows, boundaries
- [Product Architecture v2](docs/WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md) — the products, journeys and current implementation state
- [Global Strategy](docs/strategy/WOLVSTREET_GLOBAL_STRATEGY.md) and [Long-Term Roadmap](docs/strategy/WOLVSTREET_LONG_TERM_ROADMAP.md)
- [Desk Vision](docs/desk/WOLVSTREET_DESK_VISION.md) and [Intelligence Vision](docs/intelligence/WOLVS_INTELLIGENCE_VISION.md)

**Canonical implementation:** WOLVSTREET's current implementation is based on the v2 backend and the C3 frontend foundation. Legacy v1 architecture is historical and superseded. New engineering work must not derive requirements from retired v1 architecture unless a specific historical reference is required. Retired documents are in [docs/archive/](docs/archive/README.md) and are not a source of truth.

Foundational direction creates no implementation scope by itself. Engineering follows Product Architecture v2, the [Academy](docs/WOLVS_Academy_Product_Specification.md) and [Lab](docs/WOLVS_Lab_Product_Specification.md) specifications, and the [Phase 2 engineering state](docs/WOLVSTREET_Phase2_Engineering_State.md).

## Development

Run the following from the repository root in two PowerShell terminals, using your existing configured environment and database.

**Terminal 1 — backend**

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload --port 8000
```

**Terminal 2 — frontend**

```powershell
cd frontend
npm run dev
```

**Browser — http://localhost:5174/**

- `/` — the C3 opening and the five environments
- `/academy`, `/lab`, `/floor`, `/mind`, `/desk` — one foundation page per environment
- `/about`, `/access` — foundation pages
- `/auth/sign-in`, `/auth/register`, `/auth/check-email`, `/auth/verify`, `/auth/forgot`, `/auth/reset` — the WOLVSTREET ID lifecycle
- `/account`, `/account/password` — signed-in only
- `/my-academy/register/:slug` — Academy event registration
- `/admin/*` — the ADMIN-only console (Academy events, sessions and roster; identity suspend and restore)

The frontend was reset in September 2026 and rebuilt on the C3 foundation (see [frontend/README.md](frontend/README.md)). The public pages need no sign-in; `/account`, `/account/password` and `/admin/*` do, and `/admin/*` is for the admin role only. Direct links and refreshes work through Vite's SPA fallback. The backend root at port 8000 is an API status response, not the website. Port 5174 is strict: Vite reports a port conflict rather than silently moving the app.

### First-time setup only

If the backend virtual environment is missing:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Copy `backend/.env.example` to `backend/.env` only if no environment file exists; configure the intended database and secrets. Follow [database provisioning](docs/database-provisioning.md) for migrations and setup. Do not overwrite an existing `.env` or provision over user data. On macOS/Linux, activate with `source .venv/bin/activate`.

Run `npm install` inside `frontend/` only if dependencies are missing. The browser API is same-origin: the frontend calls the relative `/api/v1`, which the Vite dev server proxies to the backend on port 8000 (keeping the `Host` header). There is no CORS. The backend's `APP_ORIGIN` (default `http://localhost:5174`) is the only origin allowed to send state-changing requests and the host sessions belong to; `LOGIN_THROTTLE_SECRET` is required (see `backend/.env.example`).

## Verification and production configuration

Inside `frontend/`:

```powershell
npm run lint
node --test
npm run build
```

Builds need no API URL: the API is same-origin `/api/v1`. See [frontend instructions](frontend/README.md) for details.

No frontend hosting platform is configured in this repository. A future host must serve `frontend/dist`, serve existing assets normally, and fall back to `index.html` for unmatched frontend navigation paths, such as `/academy` or `/desk`. It must route `/api/*` on the same host to the backend, keep API routing and API error responses outside this fallback, and pass the original `Host` header through. The authentication deployment prerequisites are in the [Phase 03B cutover record](docs/WOLVSTREET_Layer1_Phase03B_Browser_Authentication_Cutover.md#11-deployment-prerequisites).

The superseded static HTML site and the legacy frontend have been removed.
