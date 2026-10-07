"""Run the security-email worker (architecture D-51; delivery protocol §14):

    python -m app.scripts.security_email_worker

It processes due verification-email intents until interrupted (Ctrl+C or
SIGTERM). Any number of workers may run at once.

The transactional email vendor is not selected yet (D-22), so no provider
adapter exists and this refuses to start. Once an adapter implementing
``app.services.security_email_delivery.SecurityEmailProvider`` exists,
``build_provider`` returns it. Until then no verification email is sent
outside the tests.
"""
import logging
import signal
import threading

from sqlmodel import create_engine

from app.core.config import Settings, get_settings
from app.services.security_email_delivery import SecurityEmailProvider
from app.services.security_email_worker import run_worker


def build_provider(settings: Settings) -> SecurityEmailProvider:
    raise SystemExit("No security-email provider adapter is implemented yet: the transactional email "
                     "vendor is not selected (D-22). The worker cannot send verification emails.")


def main() -> None:
    settings = get_settings()
    logging.basicConfig(level=settings.LOG_LEVEL)
    provider = build_provider(settings)
    engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True)
    stop = threading.Event()
    for name in ("SIGINT", "SIGTERM"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), lambda *_: stop.set())
    try:
        run_worker(engine, provider, stop)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
