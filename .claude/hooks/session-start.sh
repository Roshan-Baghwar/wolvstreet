#!/bin/bash
# SessionStart hook for Claude Code cloud sessions: makes the backend and
# frontend test suites runnable in a fresh container.
#
#   backend   Python venv at backend/.venv (the path frontend/playwright.config.js
#             expects) with backend/requirements.txt and the CI's pytest pin
#   frontend  npm install in frontend/ (oxlint, node --test, Vite, Playwright;
#             Chromium is preinstalled, so no browser download)
#   database  a throwaway local PostgreSQL 16 cluster for the opt-in
#             tests/test_postgres_*.py suites; WOLVS_TEST_POSTGRES_URL is
#             exported for the session. Test data only, never a deployment.
#
# Idempotent and non-interactive. Runs only in remote (cloud) sessions.
set -euo pipefail

if [ "${CLAUDE_CODE_REMOTE:-}" != "true" ]; then
  exit 0
fi

ROOT="${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"

# --- Backend ---------------------------------------------------------------------
VENV="$ROOT/backend/.venv"
if [ ! -x "$VENV/bin/python" ]; then
  python3 -m venv "$VENV"
fi
"$VENV/bin/pip" install --quiet --disable-pip-version-check -r "$ROOT/backend/requirements.txt" pytest==9.1.1

# --- Frontend --------------------------------------------------------------------
(cd "$ROOT/frontend" && npm install --no-audit --no-fund --no-update-notifier --loglevel=error)

# --- PostgreSQL (for the opt-in race suites) ---------------------------------------
PG_BIN="$(ls -d /usr/lib/postgresql/*/bin 2>/dev/null | sort -V | tail -1 || true)"
PG_URL="postgresql+psycopg://postgres:postgres@localhost:5432/postgres"
if [ -n "$PG_BIN" ] && id postgres >/dev/null 2>&1; then
  PG_DATA=/var/lib/postgresql/wolvs-test-data
  if [ ! -s "$PG_DATA/PG_VERSION" ]; then
    mkdir -p "$PG_DATA"
    chown postgres "$PG_DATA"
    su postgres -c "'$PG_BIN/initdb' -D '$PG_DATA' -U postgres --auth=trust" >/dev/null
  fi
  if ! su postgres -c "'$PG_BIN/pg_ctl' -D '$PG_DATA' status" >/dev/null 2>&1; then
    su postgres -c "'$PG_BIN/pg_ctl' -D '$PG_DATA' -w -o '-p 5432 -k /tmp -c max_connections=200' \
      -l /var/lib/postgresql/wolvs-test.log start" >/dev/null
  fi
  if [ -n "${CLAUDE_ENV_FILE:-}" ]; then
    echo "export WOLVS_TEST_POSTGRES_URL=\"$PG_URL\"" >> "$CLAUDE_ENV_FILE"
  fi
else
  echo "PostgreSQL not found: tests/test_postgres_*.py will be skipped." >&2
fi

if [ -n "${CLAUDE_ENV_FILE:-}" ]; then
  echo "export PATH=\"$VENV/bin:\$PATH\"" >> "$CLAUDE_ENV_FILE"
fi
