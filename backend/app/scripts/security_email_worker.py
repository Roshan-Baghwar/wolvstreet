"""Run the security-email worker (architecture D-51; delivery protocol §14):

    python -m app.scripts.security_email_worker

It processes due verification-email intents until interrupted (Ctrl+C or
SIGTERM). Any number of workers may run at once.

The transactional email vendor is not selected yet (D-22), so no production
provider adapter exists. The only provider is the local SMTP catcher
provider for development and test (app/services/security_email_local_smtp.py,
Issue #90 task B): with SECURITY_EMAIL_LOCAL_SMTP_ENABLED it delivers to an
SMTP catcher on this machine; settings outside its envelope are refused at
startup. Without it, this refuses to start, and no verification email is
sent anywhere.
"""
import logging
import signal
import threading

from sqlmodel import create_engine

from app.core.config import Settings, get_settings
from app.services.security_email_delivery import SecurityEmailProvider
from app.services.security_email_local_smtp import LocalSmtpProvider
from app.services.security_email_worker import run_worker


def build_provider(settings: Settings) -> SecurityEmailProvider:
    if settings.SECURITY_EMAIL_LOCAL_SMTP_ENABLED:
        return LocalSmtpProvider(settings)
    raise SystemExit("No security-email provider is configured: the transactional email vendor is not "
                     "selected (D-22), so no production adapter exists. For local development, enable the "
                     "local SMTP catcher provider (SECURITY_EMAIL_LOCAL_SMTP_*); it is refused outside "
                     "development and test.")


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
