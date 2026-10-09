"""The real WOLVSTREET API for the browser suite (Issue #98), never a mock.

Run by playwright.config.js with the backend's Python. It builds a fresh,
throwaway database, seeds the ACTIVE identities e2e/identity.json describes
(test values only) and serves the API on 127.0.0.1:8000, where the Vite dev
server proxies /api with the browser's Host kept (vite.config.js).

The database is SQLite in a temporary directory, built from the models as the
backend's own HTTP tests build theirs (PostgreSQL behaviour is covered by the
backend's PostgreSQL suites). The process runs from that directory, so
backend/.env is never read and no deployment setting or credential can reach
the suite.
"""
import atexit
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

E2E = Path(__file__).resolve().parent
BACKEND = E2E.parent.parent / "backend"
IDENTITY = json.loads((E2E / "identity.json").read_text(encoding="utf-8"))

workdir = Path(tempfile.mkdtemp(prefix="wolvstreet-e2e-"))
atexit.register(shutil.rmtree, workdir, ignore_errors=True)
database_url = f"sqlite:///{(workdir / 'e2e.sqlite').as_posix()}"
os.environ.update({
    "ENVIRONMENT": "test",
    "DATABASE_URL": database_url,
    "APP_ORIGIN": "http://localhost:5174",  # the Vite dev server (D-40)
    "LOGIN_THROTTLE_SECRET": "e2e-only-login-throttle-key",
    "TRUSTED_HOSTS": "",
    "TRUSTED_PROXIES": "",
    "BREACHED_PASSWORD_CHECK": "disabled",
    "TERMS_OF_SERVICE_VERSION": "terms-e2e-1",
    "PRIVACY_POLICY_VERSION": "privacy-e2e-1",
})
os.chdir(workdir)
sys.path.insert(0, str(BACKEND))

from sqlmodel import Session, SQLModel  # noqa: E402  (after the environment is fixed)

import app.models  # noqa: E402,F401  (registers every table)
from app.core.deps import engine  # noqa: E402
from app.services.identity import create_user  # noqa: E402

SQLModel.metadata.create_all(engine)
with Session(engine) as session:
    for n in range(1, IDENTITY["count"] + 1):
        create_user(session, email=IDENTITY["email"].replace("{n}", str(n)), password=IDENTITY["password"],
                    full_name=IDENTITY["full_name"])
    session.commit()

import uvicorn  # noqa: E402

from app.main import app  # noqa: E402

uvicorn.run(app, host="127.0.0.1", port=8000, log_level="warning")
