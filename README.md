# WOLVSTREET

WOLVSTREET is a trader-development ecosystem. Its public products are WOLVS Academy, a structured three-month programme, and WOLVS Floor, a planned guided-trading environment.

The main `frontend/` application is the single public and admin entry point. Start it normally and open **http://localhost:5174/** to reach the WOLVSTREET homepage. No separate static website or second frontend server is needed.

## Current structure

```text
frontend/       React + Vite: public website, login, admin console shell
backend/        Shared FastAPI service, models, migrations, tests
apps/           Future application boundaries; not separate runnable frontends
packages/       Future shared package boundaries
infra/          Local PostgreSQL compose configuration
docs/           Architecture, operations, and verification reports
```

The architecture remains a modular monolith: one shared backend and identity system. See [architecture](docs/architecture/README.md) and [target architecture](docs/architecture/target-architecture.md). Future application boundaries do not change the current two-server development workflow.

Current product and engineering truth lives in [Product Architecture v2](docs/WOLVSTREET_Product_Architecture_v2.md) and the [Phase 2 engineering state](docs/WOLVSTREET_Phase2_Engineering_State.md). Longer-term strategic and R&D thinking is kept separately in the non-normative [long-term ecosystem vision](docs/WOLVSTREET_Long_Term_Ecosystem_Vision.md).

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

- `/` — WOLVSTREET homepage
- `/academy` — Academy programme and enquiry
- `/floor` — Floor preview and interest registration
- `/about`, `/contact`, `/faq` — brand information, enquiries, and answers
- `/terms-and-conditions`, `/privacy-policy`, `/refund-policy`, `/risk-disclosure` — legal drafts
- `/login` — existing admin sign-in
- `/admin` — protected admin console (a neutral shell until V2 Academy/Lab admin screens exist)

Public pages do not require authentication. Direct links and refreshes work through Vite's SPA fallback. The backend root at port 8000 is an API status response, not the website. Port 5174 is strict: Vite reports a port conflict rather than silently moving the app.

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

No frontend hosting platform is configured in this repository. A future host must serve `frontend/dist`, serve existing assets normally, and fall back to `index.html` for unmatched frontend navigation paths, including `/academy`, `/floor`, `/login`, and `/admin/*`. Keep API routing and API error responses outside this fallback. Confirm backend CORS for the actual website origin. See [production readiness](docs/academy-v1-production-readiness.md).

The superseded static HTML site has been removed. [The unification and motion report](docs/public-frontend-refinement.md) records the audit, preserved context, and verification.
