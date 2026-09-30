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

The frontend was reset in September 2026: the previous public pages, login and admin console were removed and are rebuilt on the C3 foundation in later tasks (see [frontend/README.md](frontend/README.md)). Pages do not require authentication. Direct links and refreshes work through Vite's SPA fallback. The backend root at port 8000 is an API status response, not the website. Port 5174 is strict: Vite reports a port conflict rather than silently moving the app.

### First-time setup only

If the backend virtual environment is missing:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Copy `backend/.env.example` to `backend/.env` only if no environment file exists; configure the intended database and secrets. Follow [database provisioning](docs/database-provisioning.md) for migrations and setup. Do not overwrite an existing `.env` or provision over user data. On macOS/Linux, activate with `source .venv/bin/activate`.

Run `npm install` inside `frontend/` only if dependencies are missing. The frontend uses `VITE_API_BASE_URL` including `/api/v1`; `frontend/.env.example` documents the local value. The existing development fallback targets `http://localhost:8000/api/v1`. Backend example CORS configuration includes `http://localhost:5174`.

## Verification and production configuration

Inside `frontend/`:

```powershell
npm run lint
node --test tests/*.test.mjs
npm run build
```

Production builds require the real HTTPS `VITE_API_BASE_URL`. CI uses an explicitly non-live HTTPS fixture for compilation; it is not a release configuration. See [frontend instructions](frontend/README.md) for details.

No frontend hosting platform is configured in this repository. A future host must serve `frontend/dist`, serve existing assets normally, and fall back to `index.html` for unmatched frontend navigation paths, such as `/academy` or `/desk`. Keep API routing and API error responses outside this fallback. Confirm backend CORS for the actual website origin.

The superseded static HTML site and the legacy frontend have been removed.
