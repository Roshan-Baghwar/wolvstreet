"""Login abuse control (D-41) and trusted-proxy client IP handling.

Concurrency and transaction independence against real PostgreSQL are in
test_postgres_auth_cutover.py.
"""
from datetime import timedelta
from ipaddress import ip_network

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.core.client_ip import UNKNOWN_CLIENT, resolve_client_ip, throttle_subject
from app.core.config import get_settings
from app.core.deps import get_session
from app.core.time import utc_now_naive
from app.main import app
from app.models import AuthSession, LoginThrottle
from app.services import identity as identity_service
from app.services import login_throttle
from app.services.identity import create_user
from app.services.login_throttle import (
    delete_stale_login_throttles,
    login_throttle_counters,
    record_login_attempt,
    throttle_key_digest,
)
from tests.auth_helpers import app_client, login

PASSWORD = "correct-horse-battery"
engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)


def override_get_session():
    with Session(engine) as session:
        yield session


@pytest.fixture(autouse=True)
def database():
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    app.dependency_overrides[get_session] = override_get_session
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def limits(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "LOGIN_THROTTLE_MAX_ATTEMPTS_PER_IDENTIFIER", 3)
    monkeypatch.setattr(settings, "LOGIN_THROTTLE_MAX_ATTEMPTS_PER_IP", 5)
    monkeypatch.setattr(settings, "LOGIN_THROTTLE_WINDOW_SECONDS", 600)
    return settings


@pytest.fixture
def argon2_calls(monkeypatch):
    calls = []
    real = identity_service.verify_credential

    def spy(password, stored):
        calls.append(stored)
        return real(password, stored)

    monkeypatch.setattr(identity_service, "verify_credential", spy)
    return calls


@pytest.fixture
def clock(monkeypatch):
    state = {"now": utc_now_naive()}
    monkeypatch.setattr(login_throttle, "utc_now_naive", lambda: state["now"])
    return state


def make_user(email="person@example.com"):
    with Session(engine) as session:
        create_user(session, email=email, password=PASSWORD, full_name="Person")
        session.commit()


def client_from(ip: str):
    return app_client(client=(ip, 40000))


def counters() -> dict[str, int]:
    with Session(engine) as session:
        return {row.key_hash: row.attempts for row in session.exec(select(LoginThrottle)).all()}


# --- Counting and refusing ------------------------------------------------------------

def test_failed_attempts_are_counted_and_never_rolled_back(limits):
    make_user()
    client = client_from("203.0.113.7")
    for attempt in range(1, 4):
        assert login(client, "person@example.com", "wrong password").status_code == 401
        assert sorted(counters().values()) == [attempt, attempt]  # ip+identifier and ip


def test_over_the_limit_is_429_before_any_argon2id(limits, argon2_calls):
    make_user()
    client = client_from("203.0.113.7")
    for _ in range(3):
        assert login(client, "person@example.com", "wrong password").status_code == 401
    assert len(argon2_calls) == 3
    refused = login(client, "person@example.com", PASSWORD)  # even the correct password
    assert refused.status_code == 429
    assert refused.json()["detail"]["code"] == "login_throttled"
    assert 0 < int(refused.headers["retry-after"]) <= 600
    assert refused.headers["cache-control"] == "no-store" and "set-cookie" not in refused.headers
    assert len(argon2_calls) == 3  # no verification once throttled
    with Session(engine) as session:
        assert session.exec(select(AuthSession)).all() == []


def test_successful_logins_count_too(limits):
    make_user()
    client = client_from("203.0.113.7")
    for _ in range(3):
        assert login(client, "person@example.com", PASSWORD).status_code == 204
    assert login(client, "person@example.com", PASSWORD).status_code == 429


def test_the_counter_is_committed_before_argon2id_runs(limits, monkeypatch):
    make_user()
    seen = []
    real = identity_service.verify_credential

    def spy(password, stored):
        with Session(engine) as other:  # what any other connection can see at this moment
            seen.append(sorted(row.attempts for row in other.exec(select(LoginThrottle)).all()))
        return real(password, stored)

    monkeypatch.setattr(identity_service, "verify_credential", spy)
    login(client_from("203.0.113.7"), "person@example.com", "wrong password")
    assert seen == [[1, 1]]


def test_the_identifier_is_normalised_like_account_lookup(limits):
    make_user()
    client = client_from("203.0.113.7")
    for email in ("person@example.com", " PERSON@example.com", "Person@Example.COM "):
        login(client, email, "wrong password")
    assert sorted(counters().values()) == [3, 3]
    assert login(client, "person@example.com", PASSWORD).status_code == 429


def test_one_identifier_from_one_ip_does_not_block_other_identifiers_or_ips(limits):
    make_user("person@example.com")
    make_user("other@example.com")
    attacker = client_from("203.0.113.7")
    for _ in range(3):
        login(attacker, "person@example.com", "wrong password")
    assert login(attacker, "person@example.com", PASSWORD).status_code == 429     # 4 of 5 per-IP attempts used
    assert login(attacker, "other@example.com", PASSWORD).status_code == 204      # other identifier, same IP
    assert login(client_from("198.51.100.20"), "person@example.com", PASSWORD).status_code == 204  # victim elsewhere


def test_spraying_many_identifiers_from_one_ip_hits_the_ip_limit(limits):
    attacker = client_from("203.0.113.7")
    statuses = [login(attacker, f"user{i}@example.com", "guess guess guess").status_code for i in range(7)]
    assert statuses == [401] * 5 + [429, 429]
    assert login(client_from("198.51.100.20"), "user9@example.com", "guess").status_code == 401  # other IPs unaffected


def test_there_is_no_permanent_lockout(limits, clock):
    make_user()
    client = client_from("203.0.113.7")
    for _ in range(4):
        login(client, "person@example.com", "wrong password")
    assert login(client, "person@example.com", PASSWORD).status_code == 429
    clock["now"] += timedelta(seconds=599)
    assert login(client, "person@example.com", PASSWORD).status_code == 429
    clock["now"] += timedelta(seconds=1)  # the window has ended: a fresh one starts
    assert login(client, "person@example.com", PASSWORD).status_code == 204


def test_counters_store_only_keyed_digests(limits):
    make_user()
    login(client_from("203.0.113.7"), "person@example.com", "wrong password")
    settings = get_settings()
    expected = {
        throttle_key_digest(settings.LOGIN_THROTTLE_SECRET, "login", "ip+identifier", "203.0.113.7", "person@example.com"),
        throttle_key_digest(settings.LOGIN_THROTTLE_SECRET, "login", "ip", "203.0.113.7"),
    }
    assert set(counters()) == expected
    for key in counters():
        assert "person" not in key and "203.0.113.7" not in key and len(key) == 64
    assert throttle_key_digest("another secret", "login", "ip", "203.0.113.7") not in counters()


def test_counters_are_written_in_one_fixed_order(limits):
    settings = get_settings()
    for ip, email in (("203.0.113.7", "a@example.com"), ("198.51.100.1", "z@example.com")):
        keys = [key for key, _ in login_throttle_counters(settings, client_ip=ip, identifier=email)]
        assert keys == [
            throttle_key_digest(settings.LOGIN_THROTTLE_SECRET, "login", "ip", throttle_subject(ip)),
            throttle_key_digest(settings.LOGIN_THROTTLE_SECRET, "login", "ip+identifier",
                                throttle_subject(ip), email),
        ]


def test_record_login_attempt_counts_atomically_in_one_statement_per_counter(limits):
    now = utc_now_naive()
    with Session(engine) as db:
        decisions = [record_login_attempt(db, client_ip="203.0.113.7", identifier="a@example.com", now=now)
                     for _ in range(4)]
        db.commit()
    assert [d.allowed for d in decisions] == [True, True, True, False]
    assert decisions[-1].retry_after_seconds == 600


def test_invalid_requests_are_not_counted(limits):
    client = client_from("203.0.113.7")
    assert client.post("/api/v1/auth/login", json={"email": "not-an-email", "password": "x"}).status_code == 422
    assert counters() == {}


def test_cleanup_removes_only_ended_windows(limits):
    now = utc_now_naive()
    with Session(engine) as db:
        record_login_attempt(db, client_ip="203.0.113.7", identifier="old@example.com", now=now - timedelta(seconds=601))
        record_login_attempt(db, client_ip="198.51.100.1", identifier="new@example.com", now=now)
        db.commit()
        assert len(counters()) == 4
        assert delete_stale_login_throttles(db, now=now, limit=1) == 1
        assert delete_stale_login_throttles(db, now=now) == 1
        assert delete_stale_login_throttles(db, now=now) == 0
        db.commit()
    assert len(counters()) == 2
    with pytest.raises(ValueError):
        with Session(engine) as db:
            delete_stale_login_throttles(db, limit=0)


# --- Client IP and trusted proxies ------------------------------------------------------

def networks(*entries):
    return [ip_network(entry) for entry in entries]


@pytest.mark.parametrize("peer, forwarded, proxies, expected", [
    ("203.0.113.7", [], [], "203.0.113.7"),
    ("203.0.113.7", ["198.51.100.1"], [], "203.0.113.7"),                        # untrusted peer: header ignored
    ("203.0.113.7", ["198.51.100.1"], ["10.0.0.0/8"], "203.0.113.7"),
    ("10.0.0.2", ["198.51.100.1"], ["10.0.0.0/8"], "198.51.100.1"),              # trusted proxy vouches
    ("10.0.0.2", ["1.1.1.1, 198.51.100.1"], ["10.0.0.0/8"], "198.51.100.1"),     # client-written left part ignored
    ("10.0.0.2", ["198.51.100.1, 10.0.0.9"], ["10.0.0.0/8"], "198.51.100.1"),    # chain of trusted proxies
    ("10.0.0.2", ["198.51.100.1", "10.0.0.9"], ["10.0.0.0/8"], "198.51.100.1"),  # repeated header lines
    ("10.0.0.2", ["not-an-ip, 10.0.0.9"], ["10.0.0.0/8"], "10.0.0.9"),           # malformed: stop at the recorder
    ("10.0.0.2", [], ["10.0.0.0/8"], "10.0.0.2"),
    ("10.0.0.2", ["10.0.0.3"], ["10.0.0.0/8"], "10.0.0.3"),                      # all trusted: leftmost proxy
    ("::ffff:203.0.113.7", [], [], "203.0.113.7"),                               # IPv4-mapped IPv6
    ("testclient", ["198.51.100.1"], ["10.0.0.0/8"], UNKNOWN_CLIENT),
    (None, [], [], UNKNOWN_CLIENT),
    ("2001:db8::1", ["198.51.100.1"], ["2001:db8::/32"], "198.51.100.1"),
])
def test_client_ip_believes_forwarding_headers_only_from_trusted_proxies(peer, forwarded, proxies, expected):
    assert resolve_client_ip(peer, forwarded, networks(*proxies)) == expected


def test_ipv6_clients_are_throttled_per_64():
    assert throttle_subject("2001:db8:1:2:aaaa::1") == throttle_subject("2001:db8:1:2:bbbb::9") == "2001:db8:1:2::/64"
    assert throttle_subject("2001:db8:1:3::1") != throttle_subject("2001:db8:1:2::1")
    assert throttle_subject("203.0.113.7") == "203.0.113.7"


def test_trusted_proxy_configuration_drives_login_throttling(limits, monkeypatch):
    make_user()
    proxy = client_from("10.0.0.2")
    spoofed = {"X-Forwarded-For": "198.51.100.1"}
    # Untrusted: every request counts against the proxy address, whatever it claims.
    for _ in range(3):
        login(proxy, "person@example.com", "wrong password", headers=spoofed)
    assert login(proxy, "person@example.com", PASSWORD, headers={"X-Forwarded-For": "198.51.100.99"}).status_code == 429
    # Trusted: the forwarded client is throttled on its own.
    monkeypatch.setattr(get_settings(), "TRUSTED_PROXIES", "10.0.0.0/8")
    assert login(proxy, "person@example.com", PASSWORD, headers={"X-Forwarded-For": "198.51.100.99"}).status_code == 204


def test_forwarding_headers_from_a_direct_client_never_bypass_the_throttle(limits):
    make_user()
    client = client_from("203.0.113.7")
    for i in range(4):
        login(client, "person@example.com", "wrong password", headers={"X-Forwarded-For": f"198.51.100.{i}"})
    assert login(client, "person@example.com", PASSWORD,
                 headers={"X-Forwarded-For": "198.51.100.200", "X-Real-IP": "198.51.100.201"}).status_code == 429
