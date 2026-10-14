from functools import lru_cache
from ipaddress import IPv4Network, IPv6Network, ip_address, ip_network
from typing import Literal, Optional
from urllib.parse import urlsplit

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


_PLACEHOLDER_SECRET_WORDS = ("changeme", "replace", "testsecret", "example", "local-development")
_DEFAULT_PORTS = {"http": 80, "https": 443}


def _is_strong_secret(value: str) -> bool:
    return (len(value.encode()) >= 32 and len(set(value)) >= 12
            and not any(word in value.lower() for word in _PLACEHOLDER_SECRET_WORDS))


def _is_serialized_origin(value: str) -> bool:
    """True for an origin exactly as a browser serialises it in the ``Origin``
    header: lowercase ``scheme://host[:port]``, no default port, no path,
    query, fragment or credentials."""
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError:
        return False
    return (parsed.scheme in _DEFAULT_PORTS and bool(parsed.hostname) and value == value.lower()
            and value == f"{parsed.scheme}://{parsed.netloc}" and not parsed.username and not parsed.password
            and "*" not in value and port != _DEFAULT_PORTS[parsed.scheme])


class Settings(BaseSettings):
    """Application configuration, loaded from environment variables / .env file."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore", hide_input_in_errors=True)

    APP_NAME: str = "WOLVSTREET API"
    ENVIRONMENT: Literal["development", "test", "staging", "production"] = "development"
    API_V1_PREFIX: str = "/api/v1"

    # The Layer 1 authentication authority (architecture D-40): the only origin
    # that may send state-changing API requests, and the only host on which
    # sessions are established, consumed, renewed, revoked or cleared. The
    # browser reaches the API same-origin at /api/v1 (D-14); there is no CORS.
    # Default: the Vite development server, which proxies /api to the backend.
    APP_ORIGIN: str = "http://localhost:5174"
    TRUSTED_HOSTS: str = ""  # Empty: host validation must be supplied by the proxy.
    # Reverse proxies (IPs or CIDR networks) whose X-Forwarded-For entry is
    # believed when deriving the client IP for login throttling (D-41). Empty:
    # forwarding headers are ignored and the socket peer is the client.
    TRUSTED_PROXIES: str = ""
    LOG_LEVEL: Literal["INFO", "WARNING", "ERROR"] = "INFO"

    DATABASE_URL: str = Field(repr=False)

    # Login abuse control (D-41). The secret keys the HMAC digests that name
    # throttle counters, so no raw email address or IP is stored. Thresholds
    # and the window are implementation details (§12.2).
    LOGIN_THROTTLE_SECRET: str = Field(repr=False)
    LOGIN_THROTTLE_WINDOW_SECONDS: int = Field(default=15 * 60, gt=0, le=24 * 3600)
    LOGIN_THROTTLE_MAX_ATTEMPTS_PER_IDENTIFIER: int = Field(default=10, gt=0)  # per client IP + identifier
    LOGIN_THROTTLE_MAX_ATTEMPTS_PER_IP: int = Field(default=100, gt=0)
    # Current-password verification on authenticated password change (Phase
    # 03C): counted per identity with the same secret, window and independent
    # transaction as login (D-41), so a stolen session is not an unthrottled
    # password oracle.
    PASSWORD_CHANGE_THROTTLE_MAX_ATTEMPTS: int = Field(default=5, gt=0)
    # Email verification proves the current candidate credential (D-53), so
    # each attempt costs an Argon2id verification: counted per client IP with
    # the same secret, window and independent transaction as login (D-41).
    EMAIL_VERIFICATION_THROTTLE_MAX_ATTEMPTS_PER_IP: int = Field(default=20, gt=0)
    # Registration screens and hashes a password (Argon2id): counted per
    # client IP with the same secret, window and independent transaction as
    # login (D-41, D-50 request-level limit), before any of that work.
    REGISTRATION_THROTTLE_MAX_ATTEMPTS_PER_IP: int = Field(default=20, gt=0)
    # Verification-email resend requests: counted per client IP with the same
    # secret, window and independent transaction as login (D-41, D-50
    # request-level limit), before any identity work. Independent of the
    # per-identity cooldown and budget below.
    RESEND_VERIFICATION_THROTTLE_MAX_ATTEMPTS_PER_IP: int = Field(default=20, gt=0)
    # Password reset (D-10): requests and completions are each counted per
    # client IP with the same secret, window and independent transaction as
    # login (D-41), before any identity work. Never keyed by address, so a
    # refusal reveals nothing about any account. Completion screens and hashes
    # a password, so its limit also bounds that cost.
    PASSWORD_RESET_REQUEST_THROTTLE_MAX_ATTEMPTS_PER_IP: int = Field(default=20, gt=0)
    PASSWORD_RESET_THROTTLE_MAX_ATTEMPTS_PER_IP: int = Field(default=20, gt=0)

    # Per-identity verification-email abuse control (D-50, D-52.5), applied to
    # every new verification-email intent, registration restarts included
    # (D-53): a cooldown after the latest intent (D-49: 60 seconds) and a
    # rolling budget of committed intents. Budget and window are operational
    # settings; D-50's starting point is 5 per rolling hour.
    EMAIL_VERIFICATION_COOLDOWN_SECONDS: int = Field(default=60, ge=0)
    EMAIL_VERIFICATION_BUDGET: int = Field(default=5, gt=0)
    EMAIL_VERIFICATION_BUDGET_WINDOW_SECONDS: int = Field(default=60 * 60, gt=0)

    # Security-email intents (D-51, D-52): how long after an intent is
    # committed it may still produce an email (D-52.2). Operational setting.
    SECURITY_EMAIL_SEND_DEADLINE_SECONDS: int = Field(default=60 * 60, gt=0, le=7 * 24 * 3600)
    # Verification-token lifetime (D-49: 30 minutes), counted from generation
    # by the security-email worker at send time (D-52.1).
    EMAIL_VERIFICATION_TOKEN_LIFETIME_SECONDS: int = Field(default=30 * 60, gt=0, le=24 * 3600)
    # Bounded overlap (D-48, D-49: 10 minutes): when a newer verification
    # issuance materialises (its first token is committed), the identity's
    # earlier unconsumed tokens stay valid for at most this long after that.
    # Never longer than the token lifetime.
    EMAIL_VERIFICATION_TOKEN_OVERLAP_SECONDS: int = Field(default=10 * 60, gt=0, le=24 * 3600)

    # Password reset (D-10, D-52; Issue #136). Per identity: a cooldown after
    # the latest reset intent and a rolling budget of committed reset intents,
    # whatever became of them; refusals are silent. A reset email is owed only
    # while the person is waiting, so its send deadline is shorter than the
    # shared one (Q4). The token lives about an hour from its generation at
    # send time (D-10). Operational settings, not invariants.
    PASSWORD_RESET_COOLDOWN_SECONDS: int = Field(default=60, ge=0)
    PASSWORD_RESET_BUDGET: int = Field(default=5, gt=0)
    PASSWORD_RESET_BUDGET_WINDOW_SECONDS: int = Field(default=60 * 60, gt=0)
    PASSWORD_RESET_SEND_DEADLINE_SECONDS: int = Field(default=15 * 60, gt=0, le=24 * 3600)
    PASSWORD_RESET_TOKEN_LIFETIME_SECONDS: int = Field(default=60 * 60, gt=0, le=24 * 3600)
    # Security-email worker (D-51; delivery protocol P-5, P-7, P-11). The
    # lease is how long a claimed attempt keeps other workers off its intent;
    # a provider adapter must give up well within it. Retries back off
    # exponentially from the base, capped, with jitter, and stop at the
    # attempt limit or before the send deadline. Operational settings.
    SECURITY_EMAIL_LEASE_SECONDS: int = Field(default=5 * 60, gt=0, le=3600)
    SECURITY_EMAIL_PROVIDER_TIMEOUT_SECONDS: int = Field(default=30, gt=0)
    SECURITY_EMAIL_MAX_ATTEMPTS: int = Field(default=5, gt=0, le=50)
    SECURITY_EMAIL_RETRY_BASE_SECONDS: int = Field(default=30, gt=0)
    SECURITY_EMAIL_RETRY_MAX_SECONDS: int = Field(default=15 * 60, gt=0)
    SECURITY_EMAIL_POLL_INTERVAL_SECONDS: float = Field(default=5.0, gt=0, le=300)
    SECURITY_EMAIL_BATCH_SIZE: int = Field(default=20, gt=0, le=1000)

    # Local SMTP catcher provider (Issue #90 task B, delivery protocol Q12):
    # a non-production security-email provider that hands verification
    # emails to an SMTP catcher (e.g. Mailpit) on this machine, so the worker
    # can run end to end without a vendor (D-22). Off by default. Enabling it
    # is refused unless ENVIRONMENT is explicitly development or test and
    # the host is loopback (a loopback IP or exactly "localhost"); see
    # local_smtp_refusal and app/services/security_email_local_smtp.py.
    SECURITY_EMAIL_LOCAL_SMTP_ENABLED: bool = False
    SECURITY_EMAIL_LOCAL_SMTP_HOST: str = "127.0.0.1"
    SECURITY_EMAIL_LOCAL_SMTP_PORT: int = Field(default=1025, gt=0, lt=65536)
    SECURITY_EMAIL_LOCAL_SMTP_SENDER: str = Field(default="security@wolvstreet.localhost", max_length=254)

    # The currently published Terms of Service and Privacy Policy versions
    # (D-20, §9): stable identifiers a registration must accept and that are
    # recorded in legal_consent. Empty means no version is published, so no
    # registration can be accepted (public registration is not launch-ready
    # until the legal pages exist, C-21).
    TERMS_OF_SERVICE_VERSION: str = Field(default="", max_length=64)
    PRIVACY_POLICY_VERSION: str = Field(default="", max_length=64)

    # The currently published Academy participation-policy version (OQ-4,
    # Academy spec §9.9.3): an opaque identifier, used exactly as configured.
    # Empty means no policy is published, so discovery answers 503. A
    # ``draft-`` identifier names the mutable development draft and is
    # refused outside an explicit development or test environment
    # (academy_policy_version_refusal).
    ACADEMY_PARTICIPATION_POLICY_VERSION: str = Field(default="", max_length=64)

    # Breached-password screening of new passwords (architecture D-21): the
    # keyless Pwned Passwords k-anonymity range API, fail-open. "disabled"
    # leaves only the local policy (tests, offline development).
    BREACHED_PASSWORD_CHECK: Literal["hibp", "disabled"] = "hibp"

    @model_validator(mode="after")
    def validate_deployment(self):
        if not self.LOGIN_THROTTLE_SECRET.strip():
            raise ValueError("LOGIN_THROTTLE_SECRET is required.")
        if not _is_serialized_origin(self.APP_ORIGIN):
            raise ValueError("APP_ORIGIN must be a lowercase scheme://host[:port] origin without a path or default port.")
        proxies = self.trusted_proxy_networks  # raises ValueError on an invalid entry
        if self.SECURITY_EMAIL_PROVIDER_TIMEOUT_SECONDS * 2 > self.SECURITY_EMAIL_LEASE_SECONDS:
            # P-7: a provider call must end well within its attempt's lease,
            # or another worker may claim the intent while it is still running.
            raise ValueError("SECURITY_EMAIL_PROVIDER_TIMEOUT_SECONDS must be at most half the lease.")
        if self.EMAIL_VERIFICATION_TOKEN_OVERLAP_SECONDS > self.EMAIL_VERIFICATION_TOKEN_LIFETIME_SECONDS:
            # D-48: the overlap only ever shortens an earlier token's lifetime.
            raise ValueError("EMAIL_VERIFICATION_TOKEN_OVERLAP_SECONDS must not exceed the token lifetime.")
        refusal = local_smtp_refusal(self) or academy_policy_version_refusal(self)
        if refusal:
            raise ValueError(refusal)
        if self.ENVIRONMENT in {"staging", "production"}:
            if not self.DATABASE_URL.startswith("postgresql+psycopg://"):
                raise ValueError("Production/staging requires DATABASE_URL using postgresql+psycopg.")
            if not _is_strong_secret(self.LOGIN_THROTTLE_SECRET):
                raise ValueError("Production/staging requires a randomly generated LOGIN_THROTTLE_SECRET of at least 32 bytes.")
            hostname = urlsplit(self.APP_ORIGIN).hostname
            if ("APP_ORIGIN" not in self.model_fields_set or not self.APP_ORIGIN.startswith("https://")
                    or hostname in {"localhost", "127.0.0.1", "::1"}):
                raise ValueError("Production/staging requires an explicit HTTPS APP_ORIGIN.")
            if any(network.prefixlen == 0 for network in proxies):
                raise ValueError("Do not trust forwarding headers from every address in production/staging.")
            if "*" in self.trusted_hosts_list:
                raise ValueError("Do not configure an unrestricted trusted host in production/staging.")
        return self

    @property
    def trusted_hosts_list(self) -> list[str]:
        return [host.strip() for host in self.TRUSTED_HOSTS.split(",") if host.strip()]

    @property
    def trusted_proxy_networks(self) -> list[IPv4Network | IPv6Network]:
        return [ip_network(entry.strip(), strict=False) for entry in self.TRUSTED_PROXIES.split(",") if entry.strip()]

    @property
    def app_host(self) -> str:
        """``host[:port]`` of APP_ORIGIN, as the ``Host`` header carries it."""
        return urlsplit(self.APP_ORIGIN).netloc


_LOCAL_SMTP_ENVIRONMENTS = frozenset({"development", "test"})


def is_loopback_host(host: str) -> bool:
    """A loopback IP literal, or exactly ``localhost``. Nothing else: no
    other hostname, however it resolves, and no prefix or substring match."""
    if host == "localhost":
        return True
    try:
        return ip_address(host).is_loopback
    except ValueError:
        return False


def local_smtp_refusal(settings: "Settings") -> Optional[str]:
    """Why the local SMTP catcher provider may not be enabled with these
    settings, or None when it is disabled or inside its envelope: explicitly
    enabled, ENVIRONMENT explicitly set to development or test (the default
    does not count), a loopback host and a plain sender address. Checked at
    startup (``Settings``) and again by the provider itself."""
    if not settings.SECURITY_EMAIL_LOCAL_SMTP_ENABLED:
        return None
    if "ENVIRONMENT" not in settings.model_fields_set or settings.ENVIRONMENT not in _LOCAL_SMTP_ENVIRONMENTS:
        return "The local SMTP email provider requires ENVIRONMENT to be explicitly set to development or test."
    if not is_loopback_host(settings.SECURITY_EMAIL_LOCAL_SMTP_HOST):
        return "The local SMTP email provider only connects to a loopback host (a loopback IP or localhost)."
    sender = settings.SECURITY_EMAIL_LOCAL_SMTP_SENDER
    if sender.count("@") != 1 or any(character.isspace() for character in sender) or "<" in sender or ">" in sender:
        return "SECURITY_EMAIL_LOCAL_SMTP_SENDER must be a plain email address."
    return None


ACADEMY_POLICY_DRAFT_PREFIX = "draft-"
_DRAFT_POLICY_ENVIRONMENTS = frozenset({"development", "test"})


def academy_policy_version_refusal(settings: "Settings") -> Optional[str]:
    """Why ACADEMY_PARTICIPATION_POLICY_VERSION may not be used with these
    settings, or None (Academy spec §9.9.3). Empty is the unpublished state.
    A configured identifier is used exactly as given, so a blank or padded
    one is refused rather than trimmed. An identifier with the exact,
    case-sensitive ``draft-`` prefix (the mutable development draft) needs
    ENVIRONMENT explicitly set to development or test; the default does not
    count. This guards the environment label only: it cannot tell whether a
    process was given production database credentials, which draft mode
    excludes by deployment isolation (§9.9.3, point 7)."""
    version = settings.ACADEMY_PARTICIPATION_POLICY_VERSION
    if not version:
        return None
    if version != version.strip():  # padded, or whitespace only
        return "ACADEMY_PARTICIPATION_POLICY_VERSION must not be blank or have leading or trailing whitespace."
    if version.startswith(ACADEMY_POLICY_DRAFT_PREFIX) and (
        "ENVIRONMENT" not in settings.model_fields_set or settings.ENVIRONMENT not in _DRAFT_POLICY_ENVIRONMENTS
    ):
        return ("A draft- ACADEMY_PARTICIPATION_POLICY_VERSION requires ENVIRONMENT to be explicitly set to "
                "development or test.")
    return None


@lru_cache
def get_settings() -> Settings:
    return Settings()
