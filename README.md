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
