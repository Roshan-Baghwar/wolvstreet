"""The Layer 1 maintenance entrypoint (app/scripts/maintenance.py) on SQLite.

It runs the existing cleanup functions -- D-17 pending identities, D-38
sessions, D-41 login throttles -- each under its own transaction contract,
bounded by a batch count, and reports per part whether its work is really
done. The cleanup semantics themselves are tested in test_pending_cleanup.py,
test_auth_sessions.py and test_login_throttle.py; their PostgreSQL races in
the test_postgres_* modules. Foreign keys are enforced so a dependent row
blocks a deletion as on PostgreSQL.
"""
import hashlib
import logging
import uuid
from datetime import datetime, timedelta
from functools import partial

import pytest
from sqlalchemy import event
from sqlalchemy.exc import OperationalError
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.models import AccountStatus, AuthSession, LoginThrottle, SessionRevocationReason, UserAccount
from app.models.academy import AcademyParticipant
from app.scripts import maintenance
from app.scripts.maintenance import MaintenanceReport, TaskResult, TaskStatus, run_maintenance
from app.services import auth_sessions, identity, login_throttle
from app.services.identity import PENDING_IDENTITY_LIFETIME

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)


@event.listens_for(engine, "connect")
def enforce_foreign_keys(connection, _record):
    connection.execute("PRAGMA foreign_keys=ON")


T0 = datetime(2026, 10, 1, 9, 0)
NOW = T0 + PENDING_IDENTITY_LIFETIME + timedelta(days=60)
DAY = timedelta(days=1)


@pytest.fixture(autouse=True)
def database():
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)


# --- Helpers ---------------------------------------------------------------------------

def _digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def identity_row(email: str, *, created_at: datetime = T0, active: bool = False) -> uuid.UUID:
    user = UserAccount(email=email, full_name="Someone", hashed_password="not-a-real-hash", created_at=created_at,
                       status=AccountStatus.ACTIVE if active else AccountStatus.PENDING_VERIFICATION,
                       email_verified_at=created_at if active else None)
    with Session(engine) as session:
        session.add(user)
        session.commit()
        return user.id


def session_row(user_id: uuid.UUID, *, revoked_at: datetime | None = None) -> None:
    created = (revoked_at or NOW) - DAY
    with Session(engine) as session:
        session.add(AuthSession(user_id=user_id, token_hash=_digest(str(uuid.uuid4())), created_at=created,
                                last_seen_at=created, absolute_expires_at=created + timedelta(days=90),
                                revoked_at=revoked_at,
                                revoked_reason=SessionRevocationReason.LOGOUT.value if revoked_at else None))
        session.commit()


def throttle_row(window_started_at: datetime) -> None:
    with Session(engine) as session:
        session.add(LoginThrottle(key_hash=_digest(str(uuid.uuid4())), window_started_at=window_started_at,
                                  attempts=1))
        session.commit()


def count(model) -> int:
    with Session(engine) as session:
        return len(session.exec(select(model)).all())


def emails() -> set[str]:
    with Session(engine) as session:
        return set(session.exec(select(UserAccount.email)).all())


def block_deletion(user_id: uuid.UUID) -> None:
    """An unexpected row referring to the identity: its cleanup transaction fails."""
    with Session(engine) as session:
        session.add(AcademyParticipant(user_id=user_id))
        session.commit()


def statuses(report: MaintenanceReport) -> dict[str, tuple[int, TaskStatus]]:
    return {result.name: (result.deleted, result.status) for result in report.results}


# --- Tests -----------------------------------------------------------------------------

def test_one_run_removes_what_each_cleanup_owns_and_keeps_everything_else():
    expired = identity_row("expired@example.com")
    identity_row("fresh@example.com", created_at=NOW - DAY)
    active = identity_row("active@example.com", active=True)
    session_row(expired)                               # cascades with its identity
    session_row(active, revoked_at=NOW - 31 * DAY)     # ended more than 30 days ago (D-38)
    session_row(active, revoked_at=NOW - 29 * DAY)     # kept
    session_row(active)                                # live, kept
    throttle_row(NOW - DAY)                            # window ended
    throttle_row(NOW)                                  # current window, kept

    report = run_maintenance(engine, now=NOW)

    assert report.complete
    assert statuses(report) == {"pending_identities": (1, TaskStatus.COMPLETE),
                                "sessions": (1, TaskStatus.COMPLETE),
                                "login_throttles": (1, TaskStatus.COMPLETE)}
    assert emails() == {"fresh@example.com", "active@example.com"}
    assert count(AuthSession) == 2 and count(LoginThrottle) == 1


def test_a_run_with_nothing_to_do_is_complete_and_a_second_run_changes_nothing():
    identity_row("expired@example.com")
    assert run_maintenance(engine, now=NOW).complete
    report = run_maintenance(engine, now=NOW)
    assert report.complete
    assert all(result.deleted == 0 for result in report.results)


def test_every_part_repeats_until_its_function_returns_zero(monkeypatch):
    monkeypatch.setattr(maintenance, "delete_stale_sessions", partial(auth_sessions.delete_stale_sessions, limit=1))
    monkeypatch.setattr(maintenance, "delete_stale_login_throttles",
                        partial(login_throttle.delete_stale_login_throttles, limit=1))
    monkeypatch.setattr(maintenance, "delete_expired_pending_identities",
                        partial(identity.delete_expired_pending_identities, limit=1))
    holder = identity_row("active@example.com", active=True)
    for index in range(3):
        identity_row(f"expired{index}@example.com")
        session_row(holder, revoked_at=NOW - 40 * DAY)
        throttle_row(NOW - DAY)

    report = run_maintenance(engine, now=NOW)

    assert report.complete
    assert {name: deleted for name, (deleted, _) in statuses(report).items()} == {
        "pending_identities": 3, "sessions": 3, "login_throttles": 3}


def test_the_batch_bound_stops_a_part_and_reports_it_incomplete(monkeypatch):
    monkeypatch.setattr(maintenance, "delete_stale_sessions", partial(auth_sessions.delete_stale_sessions, limit=1))
    monkeypatch.setattr(maintenance, "delete_stale_login_throttles",
                        partial(login_throttle.delete_stale_login_throttles, limit=1))
    monkeypatch.setattr(maintenance, "delete_expired_pending_identities",
                        partial(identity.delete_expired_pending_identities, limit=1))
    holder = identity_row("active@example.com", active=True)
    for index in range(3):
        identity_row(f"expired{index}@example.com")
        session_row(holder, revoked_at=NOW - 40 * DAY)
        throttle_row(NOW - DAY)

    report = run_maintenance(engine, now=NOW, max_batches=2)

    assert not report.complete
    assert statuses(report) == {"pending_identities": (2, TaskStatus.INCOMPLETE),
                                "sessions": (2, TaskStatus.INCOMPLETE),
                                "login_throttles": (2, TaskStatus.INCOMPLETE)}
    assert run_maintenance(engine, now=NOW, max_batches=2).complete  # the next run finishes the work


def test_a_pending_identity_that_cannot_be_removed_makes_the_run_incomplete(caplog):
    blocked = identity_row("blocked@example.com", created_at=T0 - DAY)
    identity_row("expired@example.com")
    block_deletion(blocked)

    with caplog.at_level(logging.INFO):
        report = run_maintenance(engine, now=NOW)

    assert not report.complete
    assert statuses(report)["pending_identities"] == (1, TaskStatus.INCOMPLETE)
    assert emails() == {"blocked@example.com"}
    assert "maintenance.pending_identities deleted=1 status=incomplete" in caplog.text


def test_a_failing_identity_at_the_head_of_the_order_is_not_reported_as_done(monkeypatch):
    # Candidates are taken oldest first: when the oldest identities all fail,
    # a pass removes nothing and returns 0 while eligible identities wait
    # behind them. The run must not read that 0 as "nothing left" (#90 A-1).
    monkeypatch.setattr(maintenance, "delete_expired_pending_identities",
                        partial(identity.delete_expired_pending_identities, limit=1))
    blocked = identity_row("blocked@example.com", created_at=T0 - DAY)
    identity_row("waiting@example.com")
    block_deletion(blocked)

    report = run_maintenance(engine, now=NOW)

    assert statuses(report)["pending_identities"] == (0, TaskStatus.INCOMPLETE)
    assert not report.complete
    assert emails() == {"blocked@example.com", "waiting@example.com"}


def test_only_identities_eligible_when_the_run_started_count_as_left_behind(monkeypatch):
    # An identity that reaches its deadline only after the run started is
    # the next run's work, not a failure of this one.
    def registering_meanwhile(engine, *, now):
        identity_row(f"meanwhile{uuid.uuid4().hex}@example.com",
                     created_at=NOW - PENDING_IDENTITY_LIFETIME + timedelta(seconds=1))
        return identity.delete_expired_pending_identities(engine, now=now)

    monkeypatch.setattr(maintenance, "delete_expired_pending_identities", registering_meanwhile)
    identity_row("expired@example.com")
    report = run_maintenance(engine, now=NOW)
    assert statuses(report)["pending_identities"] == (1, TaskStatus.COMPLETE)
    assert len(emails()) == 2


def test_a_database_error_fails_only_its_own_part_and_keeps_committed_batches(monkeypatch, caplog):
    calls = []

    def first_batch_then_error(session, *, now):
        calls.append(now)
        if len(calls) == 1:
            return auth_sessions.delete_stale_sessions(session, now=now, limit=1)
        raise OperationalError("DELETE ...", {"secret": "parameter"}, Exception("connection lost"))

    monkeypatch.setattr(maintenance, "delete_stale_sessions", first_batch_then_error)
    holder = identity_row("active@example.com", active=True)
    session_row(holder, revoked_at=NOW - 40 * DAY)
    session_row(holder, revoked_at=NOW - 40 * DAY)
    identity_row("expired@example.com")
    throttle_row(NOW - DAY)

    with caplog.at_level(logging.INFO):
        report = run_maintenance(engine, now=NOW)

    assert not report.complete
    assert statuses(report) == {"pending_identities": (1, TaskStatus.COMPLETE),
                                "sessions": (1, TaskStatus.FAILED),
                                "login_throttles": (1, TaskStatus.COMPLETE)}
    assert count(AuthSession) == 1  # the first batch was committed on its own
    assert "maintenance.failed task=sessions error=OperationalError" in caplog.text
    assert "secret" not in caplog.text and "parameter" not in caplog.text


def test_session_and_throttle_batches_are_each_committed_in_a_fresh_session(monkeypatch):
    seen = []

    def recording(delete_batch):
        def wrapper(session, *, now):
            seen.append(session)
            return delete_batch(session, now=now, limit=1)
        return wrapper

    monkeypatch.setattr(maintenance, "delete_stale_sessions", recording(auth_sessions.delete_stale_sessions))
    monkeypatch.setattr(maintenance, "delete_stale_login_throttles",
                        recording(login_throttle.delete_stale_login_throttles))
    holder = identity_row("active@example.com", active=True)
    session_row(holder, revoked_at=NOW - 40 * DAY)
    session_row(holder, revoked_at=NOW - 40 * DAY)
    throttle_row(NOW - DAY)

    assert run_maintenance(engine, now=NOW).complete
    assert len(seen) == 3 + 2 and len({id(session) for session in seen}) == len(seen)


def test_the_entrypoint_logs_counts_and_statuses_but_no_email_address(caplog):
    identity_row("private.person@example.com")
    with caplog.at_level(logging.INFO):
        run_maintenance(engine, now=NOW)
    assert "maintenance.pending_identities deleted=1 status=complete" in caplog.text
    assert "maintenance.sessions deleted=0 status=complete" in caplog.text
    assert "maintenance.login_throttles deleted=0 status=complete" in caplog.text
    assert "private.person" not in caplog.text


def test_the_batch_bound_must_be_positive():
    with pytest.raises(ValueError):
        run_maintenance(engine, max_batches=0)


@pytest.mark.parametrize("complete, exit_code", [(True, 0), (False, 1)])
def test_the_command_exits_zero_only_when_every_part_is_complete(monkeypatch, complete, exit_code):
    disposed = []

    class FakeEngine:
        def dispose(self):
            disposed.append(True)

    status = TaskStatus.COMPLETE if complete else TaskStatus.INCOMPLETE
    monkeypatch.setattr(maintenance, "create_engine", lambda url, **kwargs: FakeEngine())
    monkeypatch.setattr(maintenance, "run_maintenance",
                        lambda engine: MaintenanceReport((TaskResult("sessions", 0, status),)))
    with pytest.raises(SystemExit) as exit_info:
        maintenance.main()
    assert exit_info.value.code == exit_code and disposed == [True]
