# WolvStreet

A proprietary trading desk, built in public — starting with one trader. The WhiteWolf...!

                    WOLVSTREET
                         │
                ┌────────┴────────┐
                │                 │
          WOLVSTREET ACADEMY   WOLVSTREET DESK
                │                 │
          ┌─────┴─────┐           │
          │           │           │
      TRAINING   GUIDED TRADING   │
          │           │           │
          └─────┬─────┘           │
                │                 │
          TRADER DEVELOPMENT      │
                │                 │
          INTERNAL EVALUATION     │
                │                 │
                └────────────► TRADERS
                                  │
                           CAPITAL ALLOCATION
                                  │
                             TRADING PROFITS

## Structure

```
wolvstreet/
├── landing/          Static marketing/waitlist page (current live site)
│   └── index.html
├── frontend/          React + Vite app (future authenticated app / journal / dashboard)
│   └── src/
├── backend/           FastAPI service
│   └── app/
│       ├── api/routes/    HTTP route handlers
│       ├── core/          Config/settings
│       ├── models/        DB models (empty until persistence is added)
│       ├── schemas/       Pydantic request/response schemas
│       └── services/      Business logic
└── README.md
```

## Target architecture direction

The repo is evolving from a simple landing + backend + demo frontend into a WOLVSTREET ecosystem architecture.

The long-term business model is:

- WOLVSTREET = parent company / ecosystem
- WOLVS = flagship social trading product
- WOLVS Academy = education product
- WOLVS Floor = guided trading / trading gym
- WOLVS Desk = internal proprietary trading operation

The target repository shape is therefore a modular monorepo:

```text
wolvstreet/
├── apps/
│   ├── web/
│   ├── wolvs/
│   ├── academy/
│   ├── floor/
│   └── admin/
├── backend/
│   └── app/
├── packages/
│   ├── types/
│   └── ui/
├── docs/
│   └── architecture/
├── infra/
│   ├── docker/
│   └── deployment/
├── README.md
├── .env.example
├── docker-compose.yml
└── .gitignore
```

This repo is not being rewritten destructively. The working code is preserved and the architecture is being clarified incrementally.

Documentation for the target architecture and the migration plan lives in:

- [docs/architecture/README.md](docs/architecture/README.md)
- [docs/architecture/target-architecture.md](docs/architecture/target-architecture.md)

## Why a landing/ folder separate from frontend/

`landing/index.html` is the static waitlist page you already have — no build step,
deploy it anywhere as-is (Vercel, Netlify, S3, GitHub Pages). `frontend/` is the
real React app for whatever comes after the waitlist stage — trader dashboard,
journal, auth, etc. Keeping them separate means the marketing page never breaks
because of app changes, and vice versa.

## Running locally

### Backend (FastAPI)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs

### Frontend (React + Vite)

```bash
cd frontend
npm install
npm run dev
```

App: http://localhost:5173

### Landing page

Just open `landing/index.html` in a browser, or serve the folder with any
static file server.

## Wiring the waitlist form to the backend

The landing page's email form currently only shows a confirmation locally. To
make it real, point its fetch call at `POST /api/v1/waitlist` on the backend
(see `backend/app/api/routes/waitlist.py`) — currently backed by an in-memory
set, swap for a real table before production.

## Environment variables

See `backend/.env.example`. Copy to `.env` and fill in as needed. Never commit
`.env` files — they're already gitignored.
