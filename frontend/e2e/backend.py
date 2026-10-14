"""The real WOLVSTREET API for the browser suite (Issue #98), never a mock.

Run by playwright.config.js with the backend's Python. It builds a fresh,
throwaway database, seeds the ACTIVE identities e2e/identity.json describes
(test values only) and serves the API on 127.0.0.1:8000, where the Vite dev
server proxies /api with the browser's Host kept (vite.config.js).

Verification email (slice B) goes the real way: the backend's own
security-email worker, with the backend's local SMTP catcher provider
(Issue #90 task B), delivers to a minimal SMTP catcher in this process on
127.0.0.1:2525. The suite reads what arrived from MAILBOX_URL. This proves the
local provider path only: there is no production email vendor (D-22), and
nothing here says anything about real delivery.

Academy event registration (Issue #106 Slice D-b) runs in the Academy spec's
draft mode (§9.9.3): ENVIRONMENT is explicitly "test", the database is this
throwaway one, and the published participation-policy version is the one
draft identifier the frontend knows (draft-academy-participation). Evidence
recorded here is test data, never policy evidence. The Academy events the
suite needs are seeded below (e2e/academy.json names them).

The database is SQLite in a temporary directory, built from the models as the
backend's own HTTP tests build theirs (PostgreSQL behaviour is covered by the
backend's PostgreSQL suites). The process runs from that directory, so
backend/.env is never read and no deployment setting or credential can reach
the suite.
"""
import atexit
import email
import faulthandler
import itertools
import json
import os
import shutil
import socketserver
import sys
import tempfile
import threading
import time
import uuid
from datetime import datetime, timezone
from email import policy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

E2E = Path(__file__).resolve().parent
BACKEND = E2E.parent.parent / "backend"
IDENTITY = json.loads((E2E / "identity.json").read_text(encoding="utf-8"))
ACADEMY = json.loads((E2E / "academy.json").read_text(encoding="utf-8"))
ADMIN = json.loads((E2E / "admin.json").read_text(encoding="utf-8"))
SMTP_PORT = 2525
MAILBOX_PORT = 8025  # GET / → every caught message, as JSON

workdir = Path(tempfile.mkdtemp(prefix="wolvstreet-e2e-"))
atexit.register(shutil.rmtree, workdir, ignore_errors=True)
database_url = f"sqlite:///{(workdir / 'e2e.sqlite').as_posix()}"
os.environ.update({
    "ENVIRONMENT": "test",
    "DATABASE_URL": database_url,
    "APP_ORIGIN": "http://localhost:5174",  # the Vite dev server (D-40); the verification link's origin
    "LOGIN_THROTTLE_SECRET": "e2e-only-login-throttle-key",
    "TRUSTED_HOSTS": "",
    "TRUSTED_PROXIES": "",
    "BREACHED_PASSWORD_CHECK": "disabled",
    "TERMS_OF_SERVICE_VERSION": "terms-e2e-1",
    "PRIVACY_POLICY_VERSION": "privacy-e2e-1",
    "ACADEMY_PARTICIPATION_POLICY_VERSION": ACADEMY["policy_version"],  # draft mode, test only (§9.9.3)
    "SECURITY_EMAIL_LOCAL_SMTP_ENABLED": "true",
    "SECURITY_EMAIL_LOCAL_SMTP_HOST": "127.0.0.1",
    "SECURITY_EMAIL_LOCAL_SMTP_PORT": str(SMTP_PORT),
    "SECURITY_EMAIL_POLL_INTERVAL_SECONDS": "0.2",
})
os.chdir(workdir)
sys.path.insert(0, str(BACKEND))


# --- The SMTP catcher and its mailbox --------------------------------------------------

caught: list[dict] = []
caught_lock = threading.Lock()


class SmtpCatcher(socketserver.StreamRequestHandler):
    """Accepts every message: just enough SMTP for the backend's provider
    (EHLO, MAIL, RCPT, DATA, QUIT)."""

    def reply(self, line: str) -> None:
        self.wfile.write(f"{line}\r\n".encode())

    def handle(self) -> None:
        self.reply("220 e2e-catcher")
        while line := self.rfile.readline():
            verb = line.decode(errors="replace").strip().split(" ", 1)[0].upper()
            if verb in ("EHLO", "HELO"):
                self.reply("250 e2e-catcher")
            elif verb in ("MAIL", "RCPT", "RSET", "NOOP"):
                self.reply("250 OK")
            elif verb == "DATA":
                self.reply("354 End data with <CR><LF>.<CR><LF>")
                data = bytearray()
                while (chunk := self.rfile.readline()) not in (b".\r\n", b""):
                    data += chunk[1:] if chunk.startswith(b"..") else chunk
                message = email.message_from_bytes(bytes(data), policy=policy.default)
                with caught_lock:
                    caught.append({"to": message["To"], "subject": message["Subject"],
                                   "body": message.get_content()})
                self.reply("250 OK queued")
            elif verb == "QUIT":
                self.reply("221 Bye")
                return
            else:
                self.reply("502 Not implemented")


class Mailbox(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802 (http.server's name)
        with caught_lock:
            body = json.dumps(caught).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args) -> None:  # quiet
        pass


class ThreadingTCPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


smtp_server = ThreadingTCPServer(("127.0.0.1", SMTP_PORT), SmtpCatcher)
threading.Thread(target=smtp_server.serve_forever, daemon=True).start()
mailbox_server = ThreadingHTTPServer(("127.0.0.1", MAILBOX_PORT), Mailbox)
threading.Thread(target=mailbox_server.serve_forever, daemon=True).start()


# --- The database, the worker and the API -----------------------------------------------

from sqlmodel import Session, SQLModel  # noqa: E402  (after the environment is fixed)

import app.models  # noqa: E402,F401  (registers every table)
from app.core.config import get_settings  # noqa: E402
from app.core.deps import engine  # noqa: E402
from app.services.identity import create_user  # noqa: E402
from app.services.security_email_local_smtp import LocalSmtpProvider  # noqa: E402
from app.services.security_email_worker import run_worker  # noqa: E402

SQLModel.metadata.create_all(engine)
with Session(engine) as session:
    for n in range(1, IDENTITY["count"] + 1):
        create_user(session, email=IDENTITY["email"].replace("{n}", str(n)), password=IDENTITY["password"],
                    full_name=IDENTITY["full_name"])
    session.commit()


def seed_academy() -> None:
    """The published Academy events of e2e/academy.json, each with one online
    session a week ahead. "fill" places a seeded registration (through the
    real registration service, so with its acknowledgement) to make an event
    full."""
    from datetime import timedelta

    from app.core.time import utc_now_naive
    from app.models import (AcademyDeliveryMode, AcademyEvent, AcademyEventSession, AcademyEventStatus,
                            AcademyEventType, AcademyParticipationPolicy)
    from app.services import academy_registrations

    now = utc_now_naive()
    with Session(engine) as session:
        operator = create_user(session, email=ACADEMY["operator_email"], password=IDENTITY["password"], full_name="E2E Operator")
        filler = create_user(session, email=ACADEMY["filler_email"], password=IDENTITY["password"], full_name="E2E Filler")
        session.commit()
        for spec in ACADEMY["events"]:
            event = AcademyEvent(
                slug=spec["slug"], title=spec["title"], event_type=AcademyEventType.OPEN_SESSION,
                status=AcademyEventStatus.PUBLISHED, published_at=now - timedelta(days=3),
                delivery_mode=AcademyDeliveryMode.ONLINE, timezone="Asia/Kolkata",
                capacity=spec.get("capacity"), waitlist_enabled=spec.get("waitlist", False),
                registration_closes_at=now - timedelta(days=1) if spec.get("closed") else None,
                participation_policy=AcademyParticipationPolicy.ACADEMY_PARTICIPATION if spec.get("covered", True) else None,
                created_by_id=operator.id, updated_by_id=operator.id,
            )
            session.add(event)
            session.flush()
            starts_at = now + timedelta(days=7)
            session.add(AcademyEventSession(event_id=event.id, starts_at=starts_at, ends_at=starts_at + timedelta(hours=2),
                                            delivery_mode=AcademyDeliveryMode.ONLINE, created_by_id=operator.id,
                                            updated_by_id=operator.id))
            session.commit()
            if spec.get("fill"):
                academy_registrations.register(session, event.id, user_id=filler.id,
                                               participation_policy_version=ACADEMY["policy_version"])
                session.commit()


seed_academy()


def seed_admin() -> None:
    """The admin console's identities (Milestone B-1, B-2a, B-2b): three ADMIN
    accounts (one per admin spec, for the login throttle), one STAFF-only
    account and one role-less participant for the lifecycle spec, all through
    the real create_user, and the event of
    e2e/admin.json, published, online and covered, with one session."""
    from datetime import timedelta

    from app.core.time import utc_now_naive
    from app.models import (AcademyDeliveryMode, AcademyEvent, AcademyEventSession, AcademyEventStatus,
                            AcademyEventType, AcademyParticipationPolicy, IdentityRole)

    now = utc_now_naive()
    with Session(engine) as session:
        admin = create_user(session, email=ADMIN["admin_email"], password=IDENTITY["password"], full_name="E2E Admin",
                            roles=[IdentityRole.ADMIN])
        create_user(session, email=ADMIN["sessions_admin_email"], password=IDENTITY["password"], full_name="E2E Sessions Admin",
                    roles=[IdentityRole.ADMIN])
        create_user(session, email=ADMIN["lifecycle_admin_email"], password=IDENTITY["password"], full_name="E2E Lifecycle Admin",
                    roles=[IdentityRole.ADMIN])
        create_user(session, email=ADMIN["lifecycle_participant_email"], password=IDENTITY["password"],
                    full_name="E2E Lifecycle Participant")
        create_user(session, email=ADMIN["staff_email"], password=IDENTITY["password"], full_name="E2E Staff",
                    roles=[IdentityRole.STAFF])
        session.commit()
        event = AcademyEvent(
            slug=ADMIN["event"]["slug"], title=ADMIN["event"]["title"], event_type=AcademyEventType.WORKSHOP,
            status=AcademyEventStatus.PUBLISHED, published_at=now - timedelta(days=1),
            delivery_mode=AcademyDeliveryMode.ONLINE, timezone="Asia/Kolkata",
            participation_policy=AcademyParticipationPolicy.ACADEMY_PARTICIPATION,
            created_by_id=admin.id, updated_by_id=admin.id,
        )
        session.add(event)
        session.flush()
        starts_at = now + timedelta(days=10)
        session.add(AcademyEventSession(event_id=event.id, starts_at=starts_at, ends_at=starts_at + timedelta(hours=2),
                                        delivery_mode=AcademyDeliveryMode.ONLINE, created_by_id=admin.id,
                                        updated_by_id=admin.id))
        session.commit()


seed_admin()


def seed_roster() -> None:
    """The registration roster's fixture (Milestone B-3): one ADMIN for the
    roster spec, four role-less participants and the three events of
    e2e/admin.json, published, online and covered, each with one session a
    week ahead. Every registration goes through the real registration
    services in the draft policy mode, so each has its acknowledgement.

    The roster event has capacity 1 and a waitlist. In this order: the
    cancelled participant registers and cancels with their own reason; the
    requeued participant registers and cancels; the confirmed participant
    takes the place; the waitlisted participant is waitlisted; the requeued
    participant registers again, re-activating their row as waitlisted. So the
    registration order is cancelled, requeued, confirmed, waitlisted, while the
    waitlist order is waitlisted, requeued; and the requeued row keeps a stale
    confirmed_at. The cancelled event holds one confirmed registration of the
    confirmed participant and is then cancelled; the empty event has none."""
    from datetime import timedelta

    from app.core.time import utc_now_naive
    from app.models import (AcademyDeliveryMode, AcademyEvent, AcademyEventSession, AcademyEventStatus,
                            AcademyEventType, AcademyParticipationPolicy, IdentityRole)
    from app.services import academy_events, academy_registrations

    now = utc_now_naive()
    with Session(engine) as session:
        admin = create_user(session, email=ADMIN["roster_admin_email"], password=IDENTITY["password"],
                            full_name="E2E Roster Admin", roles=[IdentityRole.ADMIN])
        people = {
            role: create_user(session, email=ADMIN[f"roster_{role}_email"], password=IDENTITY["password"],
                              full_name=f"E2E Roster {role.capitalize()}")
            for role in ("confirmed", "waitlisted", "requeued", "cancelled")
        }
        session.commit()

        def event(spec: dict, **fields) -> uuid.UUID:
            row = AcademyEvent(
                slug=spec["slug"], title=spec["title"], event_type=AcademyEventType.WORKSHOP,
                status=AcademyEventStatus.PUBLISHED, published_at=now - timedelta(days=1),
                delivery_mode=AcademyDeliveryMode.ONLINE, timezone="Asia/Kolkata",
                participation_policy=AcademyParticipationPolicy.ACADEMY_PARTICIPATION,
                created_by_id=admin.id, updated_by_id=admin.id, **fields,
            )
            session.add(row)
            session.flush()
            starts_at = now + timedelta(days=7)
            session.add(AcademyEventSession(event_id=row.id, starts_at=starts_at, ends_at=starts_at + timedelta(hours=2),
                                            delivery_mode=AcademyDeliveryMode.ONLINE, created_by_id=admin.id,
                                            updated_by_id=admin.id))
            session.commit()
            return row.id

        def register(event_id: uuid.UUID, role: str):
            time.sleep(0.02)  # distinct registration times, even with a coarse clock
            registration = academy_registrations.register(session, event_id, user_id=people[role].id,
                                                          participation_policy_version=ACADEMY["policy_version"])
            session.commit()
            return registration

        def cancel_own(registration, role: str, reason: str | None = None) -> None:
            academy_registrations.cancel_own_registration(session, registration.id, user_id=people[role].id, reason=reason)
            session.commit()

        roster = event(ADMIN["roster_event"], capacity=1, waitlist_enabled=True)
        cancel_own(register(roster, "cancelled"), "cancelled", ADMIN["roster_private_reason"])
        cancel_own(register(roster, "requeued"), "requeued")
        register(roster, "confirmed")
        register(roster, "waitlisted")
        register(roster, "requeued")

        event(ADMIN["roster_empty_event"])

        cancelled = event(ADMIN["roster_cancelled_event"])
        register(cancelled, "confirmed")
        academy_events.cancel_event(session, cancelled, actor_id=admin.id, reason="E2E roster event called off")
        session.commit()


seed_roster()


def seed_identities() -> None:
    """The identity lifecycle's fixture (G-3B): one ADMIN for the identities
    spec and three role-less ACTIVE identities (e2e/admin.json), all through
    the real create_user, so nothing depends on email."""
    from app.models import IdentityRole

    with Session(engine) as session:
        create_user(session, email=ADMIN["identities_admin_email"], password=IDENTITY["password"],
                    full_name="E2E Identities Admin", roles=[IdentityRole.ADMIN])
        for key, name in (("identities_lifecycle_email", "E2E Lifecycle Person"),
                          ("identities_stale_email", "E2E Stale Person"),
                          ("identities_lost_email", "E2E Lost Person")):
            create_user(session, email=ADMIN[key], password=IDENTITY["password"], full_name=name)
        session.commit()


seed_identities()

stop_worker = threading.Event()
threading.Thread(target=run_worker, args=(engine, LocalSmtpProvider(get_settings()), stop_worker), daemon=True).start()
atexit.register(stop_worker.set)

import uvicorn  # noqa: E402

from app.main import app  # noqa: E402

# --- Diagnostics (the suite's own harness; nothing here changes the API) -----------------
# Added for the intermittent /auth/me stall (Issue #98). With the request
# traces they localized it to a race window: the request started while the
# test changed Playwright interception, and never reached the proxy or here.
# Why it stays unanswered inside Playwright/Chromium is not proven. These
# leave evidence for any future stall; they fix nothing.
#
# A request slower than SLOW_SECONDS is logged when it finishes, and one still
# in flight after STALL_SECONDS dumps every thread's stack once. Healthy runs
# print nothing. Output goes to stderr, which Playwright pipes (it discards a
# web server's stdout).
#
# What is logged: the method and the path (`scope["path"]`, which never
# includes the query string). Never a body, header, cookie, session token or
# verification token (those are in bodies, cookies or the URL fragment, which
# a browser never sends). faulthandler prints file, line and function names
# only, never variable values. Writing a diagnostic can never replace a
# request's own outcome, and a failing watchdog is reported, never fatal.
#
# WOLVS_E2E_REQUEST_LOG=1 (a diagnostic run only; off by default) also logs
# every request's start and finish with a UTC timestamp, the same fields and
# the status, to correlate one request across the browser, the Vite proxy
# (WOLVS_E2E_PROXY_DEBUG) and here.
SLOW_SECONDS = 2.0
STALL_SECONDS = 8.0
REQUEST_LOG = os.environ.get("WOLVS_E2E_REQUEST_LOG") == "1"
request_ids = itertools.count(1)  # unique per request; id(scope) can be reused
in_flight: dict[int, tuple[str, str, float]] = {}
in_flight_lock = threading.Lock()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def diagnose(message: str, *, stacks: bool = False) -> None:
    try:
        print(f"[e2e-diag] {message}", file=sys.stderr, flush=True)
        if stacks:
            faulthandler.dump_traceback(file=sys.stderr, all_threads=True)
    except Exception:  # noqa: BLE001 (a diagnostic must never raise into the app)
        pass


class RequestTimer:
    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.inner(scope, receive, send)
        key, started = next(request_ids), time.monotonic()
        with in_flight_lock:
            in_flight[key] = (scope["method"], scope["path"], started)
        status = None

        async def send_status(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        if REQUEST_LOG:
            diagnose(f"{utc_now()} backend start #{key} {scope['method']} {scope['path']}")
        try:
            await self.inner(scope, receive, send_status if REQUEST_LOG else send)
        finally:
            with in_flight_lock:
                in_flight.pop(key, None)
            elapsed = time.monotonic() - started
            if REQUEST_LOG:
                diagnose(f"{utc_now()} backend finish #{key} {scope['method']} {scope['path']} "
                         f"{status} {elapsed * 1000:.0f}ms")
            if elapsed > SLOW_SECONDS:
                diagnose(f"slow request {scope['method']} {scope['path']} {elapsed:.1f}s")


def stall_watchdog():
    reported = set()
    while True:
        time.sleep(1)
        try:
            now = time.monotonic()
            with in_flight_lock:
                total = len(in_flight)
                stalled = [(key, method, path, now - started) for key, (method, path, started) in in_flight.items()
                           if now - started > STALL_SECONDS and key not in reported]
                reported.intersection_update(in_flight)  # forget finished requests
            for key, method, path, age in stalled:
                reported.add(key)
                diagnose(f"request in flight {age:.1f}s: {method} {path}; {total} in flight; "
                         f"{threading.active_count()} threads; stacks follow", stacks=True)
        except Exception as exc:  # noqa: BLE001 (keep watching; never take the harness down)
            diagnose(f"watchdog error {type(exc).__name__}")


threading.Thread(target=stall_watchdog, daemon=True).start()
uvicorn.run(RequestTimer(app), host="127.0.0.1", port=8000, log_level="warning")
