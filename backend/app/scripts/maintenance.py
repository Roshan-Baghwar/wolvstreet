"""Run one Layer 1 maintenance pass (architecture D-17, D-38, D-41):

    python -m app.scripts.maintenance

It runs the existing housekeeping, each part under its own contract and
unchanged:

    pending identities  delete_expired_pending_identities (D-17): owns its
                        transactions, one per identity
    sessions            delete_stale_sessions (D-38): one batch per
                        transaction, committed here
    login throttles     delete_stale_login_throttles (D-41): the same

Each part repeats until its function returns 0, at most
``MAINTENANCE_MAX_BATCHES`` times, and reports one status:

    complete     nothing it is responsible for is left
    incomplete   the batch bound was reached, or pending identities that
                 were eligible when the run started are still there (a
                 deletion failed and was logged by the service, the
                 identity was locked, or the bound was reached)
    failed       a database error ended it; the other parts still run

The pending check matters because candidates are taken oldest first: an
identity whose deletion keeps failing stays at the head of every pass, so a
pass returning 0 does not prove the D-17 guarantee holds.

The exit status is 0 only when every part is complete. A run makes no
network calls and holds no lock across identities, so it is safe to repeat
and to run concurrently with the API, the security-email worker and another
run (``SKIP LOCKED``); a concurrent run may make this one report
``incomplete``. Nothing schedules it: when and how often it runs is a
deployment concern, and correctness never depends on it.
"""
import logging
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Callable, Optional

from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session, create_engine

from app.core.config import get_settings
from app.core.time import utc_now_naive
from app.services.auth_sessions import delete_stale_sessions
from app.services.identity import delete_expired_pending_identities, expired_pending_identities
from app.services.login_throttle import delete_stale_login_throttles

logger = logging.getLogger("app.maintenance")

MAINTENANCE_MAX_BATCHES = 100


class TaskStatus(str, Enum):
    COMPLETE = "complete"
    INCOMPLETE = "incomplete"
    FAILED = "failed"


@dataclass(frozen=True)
class TaskResult:
    name: str
    deleted: int
    status: TaskStatus


@dataclass(frozen=True)
class MaintenanceReport:
    results: tuple[TaskResult, ...]

    @property
    def complete(self) -> bool:
        return all(result.status == TaskStatus.COMPLETE for result in self.results)


def _failed(name: str, deleted: int, exc: SQLAlchemyError) -> TaskResult:
    # The error class only: messages can carry SQL parameters.
    logger.warning("maintenance.failed task=%s error=%s", name, type(exc).__name__)
    return TaskResult(name, deleted, TaskStatus.FAILED)


def _pending_identities(engine: Engine, *, now: Optional[datetime], max_batches: int) -> TaskResult:
    name = "pending_identities"
    started = now or utc_now_naive()
    deleted = 0
    try:
        for _ in range(max_batches):
            # ``now`` stays None in normal runs, so each identity reads its
            # own ``now`` after its lock, as the service intends.
            removed = delete_expired_pending_identities(engine, now=now)
            deleted += removed
            if removed == 0:
                break
        with Session(engine) as session:
            left = expired_pending_identities(session, now=started, limit=1)
    except SQLAlchemyError as exc:
        return _failed(name, deleted, exc)
    return TaskResult(name, deleted, TaskStatus.INCOMPLETE if left else TaskStatus.COMPLETE)


def _batches(engine: Engine, name: str, delete_batch: Callable[..., int], *, now: Optional[datetime],
             max_batches: int) -> TaskResult:
    deleted = 0
    try:
        for _ in range(max_batches):
            with Session(engine) as session:
                removed = delete_batch(session, now=now)
                session.commit()
            if removed == 0:
                return TaskResult(name, deleted, TaskStatus.COMPLETE)
            deleted += removed
    except SQLAlchemyError as exc:
        return _failed(name, deleted, exc)
    return TaskResult(name, deleted, TaskStatus.INCOMPLETE)


def run_maintenance(engine: Engine, *, now: Optional[datetime] = None,
                    max_batches: int = MAINTENANCE_MAX_BATCHES) -> MaintenanceReport:
    """Run every maintenance part once; see the module docstring."""
    if max_batches <= 0:
        raise ValueError("max_batches must be positive.")
    results = (
        _pending_identities(engine, now=now, max_batches=max_batches),
        _batches(engine, "sessions", delete_stale_sessions, now=now, max_batches=max_batches),
        _batches(engine, "login_throttles", delete_stale_login_throttles, now=now, max_batches=max_batches),
    )
    for result in results:
        level = logging.INFO if result.status == TaskStatus.COMPLETE else logging.WARNING
        logger.log(level, "maintenance.%s deleted=%d status=%s", result.name, result.deleted, result.status.value)
    return MaintenanceReport(results)


def main() -> None:
    settings = get_settings()
    logging.basicConfig(level=settings.LOG_LEVEL)
    engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True)
    try:
        report = run_maintenance(engine)
    finally:
        engine.dispose()
    raise SystemExit(0 if report.complete else 1)


if __name__ == "__main__":
    main()
