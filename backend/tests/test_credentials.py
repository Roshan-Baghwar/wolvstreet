"""Layer 1 password credential foundation (architecture D-08, D-21): policy,
common/breached-password screening, Argon2id hashing and the bcrypt upgrade."""
import hashlib
import logging

import bcrypt
import pytest
from argon2 import PasswordHasher, Type, extract_parameters
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.core import passwords
from app.core.deps import get_session
from app.core.passwords import ARGON2_PARAMETERS, hash_password, verify_and_update, verify_password
from app.main import app
from app.models import AccountStatus, UserAccount
from app.services import credentials
from app.services.credentials import PasswordRejected, assess_new_password, set_password, verify_user_password
from app.services.credentials import breach
from app.services.credentials.breach import BreachStatus, NoBreachCheck, RangeLookupChecker
from app.services.credentials.policy import (
    PasswordPolicyViolation,
    common_passwords,
    is_common_password,
    is_contextual_password,
    validate_password_policy,
)
from app.services.identity import authenticate, register_account

GOOD = "tulip orbit canyon lantern"
EMAIL, NAME = "asha.rao@example.com", "Asha Rao"

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)


@pytest.fixture
def db():
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


def bcrypt_hash(password: str, prefix: str = "$2b$") -> str:
    return prefix + bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=4)).decode()[4:]


def stored_hash(email: str) -> str:
    with Session(engine) as session:
        return session.exec(select(UserAccount.hashed_password).where(UserAccount.email == email)).one()


def add_account(session: Session, *, hashed_password: str, email: str = EMAIL,
                status: AccountStatus = AccountStatus.ACTIVE) -> UserAccount:
    from app.core.time import utc_now_naive
    user = UserAccount(email=email, full_name=NAME, hashed_password=hashed_password, status=status,
                       email_verified_at=None if status == AccountStatus.PENDING_VERIFICATION else utc_now_naive())
    session.add(user)
    session.commit()
    return user


class RecordingFetcher:
    """Fake range provider that records exactly what would leave the process."""

    def __init__(self, breached: tuple[str, ...] = (), fail: bool = False):
        self.sent: list[str] = []
        self._fail = fail
        self._suffixes = {hashlib.sha1(p.encode()).hexdigest().upper(): 42 for p in breached}

    def __call__(self, prefix: str) -> str:
        self.sent.append(prefix)
        if self._fail:
            raise TimeoutError("provider down")
        lines = [f"{digest[5:]}:{count}" for digest, count in self._suffixes.items() if digest.startswith(prefix)]
        return "\r\n".join(lines + ["0000000000000000000000000000000000A:0"])  # a padding entry


# --- Password policy ------------------------------------------------------------

@pytest.mark.parametrize("length, accepted", [(11, False), (12, True), (128, True), (129, False)])
def test_length_boundaries(length, accepted):
    password = ("tulip orbit canyon lantern " * 6)[:length]
    assert len(password) == length
    if accepted:
        validate_password_policy(password)
    else:
        with pytest.raises(PasswordPolicyViolation, match="at (least 12|most 128) characters"):
            validate_password_policy(password)


def test_length_is_counted_in_characters_not_bytes():
    validate_password_policy("é" * 60 + "tulip orbit")      # 71 characters, 131 bytes
    validate_password_policy("鹰" * 10 + "a雨")             # 12 characters, 37 bytes
    with pytest.raises(PasswordPolicyViolation, match="at least 12"):
        validate_password_policy("鹰雨" * 5 + "x")          # 11 characters, 31 bytes


@pytest.mark.parametrize("password", [
    "tulip orbit canyon lantern",          # passphrase with spaces
    "  leading and trailing  ",            # spaces are significant, not trimmed
    "all lower case words here",           # no upper case, digit or symbol needed
    "ALLUPPERCASEWORDS",
    "8392016475930",                       # digits only, not a sequence
    "Grüße aus München 🐺",                # Unicode and emoji
    "x7$Kq!2vR9#mLp@4wZ",                  # password-manager style
])
def test_no_composition_rules_and_passphrases_accepted(password):
    validate_password_policy(password, email=EMAIL, full_name=NAME)


@pytest.mark.parametrize("password", [
    "WOLVSTREET2026", "wolvstreet!!!!", "Wolv Street 2026!", "W0lvStr33t2026", "wolvs123456789",
    "MyWolvstreet1",
])
def test_wolvstreet_contextual_passwords_rejected(password):
    with pytest.raises(PasswordPolicyViolation, match="WOLVSTREET"):
        validate_password_policy(password)


@pytest.mark.parametrize("password", [
    "asha.rao@example.com", "ASHA.RAO@EXAMPLE.COM", "asharao123456", "Asha Rao 2026!!",
    "AshaRao@2026", "rao.asha.1990", "asha.rao.example",
])
def test_email_and_name_contextual_passwords_rejected(password):
    with pytest.raises(PasswordPolicyViolation, match="email address or your name"):
        validate_password_policy(password, email=EMAIL, full_name=NAME)


def test_contextual_terms_inside_a_strong_passphrase_are_allowed():
    assert not is_contextual_password("my wolvstreet journey began on a rainy tuesday")
    assert not is_contextual_password("asha prefers long quiet mountain walks", email=EMAIL, full_name=NAME)
    # Without context, a name is just a word.
    assert not is_contextual_password("asharao123456")


def test_no_silent_truncation_long_passwords_are_distinct():
    base = "tulip orbit canyon lantern " * 3          # 81 characters, beyond bcrypt's 72 bytes
    stored = hash_password(base + "one")
    assert verify_password(base + "one", stored)
    assert not verify_password(base + "two", stored)
    assert not verify_password(base, stored)


def test_unencodable_password_is_rejected_by_policy_and_never_crashes_hashing():
    with pytest.raises(PasswordPolicyViolation):
        validate_password_policy("tulip orbit \ud800 canyon")
    assert verify_and_update("tulip orbit \ud800 canyon", hash_password(GOOD)).valid is False
    with pytest.raises(ValueError):
        hash_password("tulip orbit \ud800 canyon")


# --- Common / weak passwords ----------------------------------------------------

@pytest.mark.parametrize("password", [
    "password1234", "Password2026!", "P@ssw0rd12345", "pass word 1234", "iloveyou1234", "qwerty123456",
    "1q2w3e4r5t6y", "letmein!!!!!!", "Football2026", "aaaaaaaaaaaa", " " * 12, "abcabcabcabc",
    "abababababab", "123456789012", "abcdefghijklm", "qwertyuiopas", "0987654321098", "abcdefgh1234",
    "2026asdfghjk", "zyxwvu123456",
])
def test_common_and_trivial_passwords_rejected(password):
    assert is_common_password(password)
    with pytest.raises(PasswordPolicyViolation, match="too common"):
        validate_password_policy(password)


@pytest.mark.parametrize("password", [GOOD, "my password is a long sentence", "football is my favourite sport"])
def test_non_common_passwords_allowed(password):
    assert not is_common_password(password)
    validate_password_policy(password)


def test_blocklist_is_a_maintainable_local_file():
    entries = common_passwords()
    assert {"password", "iloveyou", "qwerty"} <= entries
    assert all(entry == entry.casefold() and not entry.startswith("#") for entry in entries)


# --- Breached-password screening ------------------------------------------------

def test_breached_password_rejected():
    fetcher = RecordingFetcher(breached=(GOOD,))
    with pytest.raises(PasswordRejected, match="data breach"):
        assess_new_password(GOOD, breach_checker=RangeLookupChecker(fetcher))


def test_unbreached_password_allowed_and_padding_ignored():
    fetcher = RecordingFetcher(breached=("some other passphrase",))
    assess_new_password(GOOD, breach_checker=RangeLookupChecker(fetcher))
    assert RangeLookupChecker(fetcher).check(GOOD) is BreachStatus.NOT_FOUND


def test_padding_entry_with_zero_count_is_not_a_breach():
    digest = hashlib.sha1(GOOD.encode()).hexdigest().upper()
    checker = RangeLookupChecker(lambda prefix: f"{digest[5:]}:0\r\n")
    assert checker.check(GOOD) is BreachStatus.NOT_FOUND


def test_only_the_five_character_hash_prefix_leaves_the_process(caplog):
    fetcher = RecordingFetcher(breached=(GOOD,))
    caplog.set_level(logging.DEBUG)
    RangeLookupChecker(fetcher).check(GOOD)
    digest = hashlib.sha1(GOOD.encode()).hexdigest().upper()
    assert fetcher.sent == [digest[:5]]
    assert GOOD not in caplog.text and digest[5:] not in caplog.text


@pytest.mark.parametrize("failure", [TimeoutError("down"), OSError("dns"), ValueError("garbage")])
def test_provider_unavailable_fails_open_but_local_policy_still_applies(failure, caplog):
    def broken(prefix):
        raise failure
    checker = RangeLookupChecker(broken)
    assert checker.check(GOOD) is BreachStatus.UNAVAILABLE
    assess_new_password(GOOD, breach_checker=checker)                 # fail-open: accepted
    with pytest.raises(PasswordRejected, match="too common"):
        assess_new_password("password1234", breach_checker=checker)   # local policy still authoritative
    with pytest.raises(PasswordRejected, match="WOLVSTREET"):
        assess_new_password("wolvstreet2026", breach_checker=checker)
    assert GOOD not in caplog.text and hashlib.sha1(GOOD.encode()).hexdigest().upper()[5:] not in caplog.text


def test_local_policy_runs_before_any_external_lookup():
    fetcher = RecordingFetcher()
    with pytest.raises(PasswordRejected):
        assess_new_password("short", breach_checker=RangeLookupChecker(fetcher))
    assert fetcher.sent == []


def test_hibp_request_carries_only_the_prefix(monkeypatch):
    captured = {}

    class Response:
        status = 200
        def __enter__(self): return self
        def __exit__(self, *exc): return False
        def read(self): return b"0000000000000000000000000000000000A:0\r\n"

    def fake_urlopen(request, timeout):
        captured.update(url=request.full_url, headers=dict(request.header_items()), data=request.data, timeout=timeout)
        return Response()

    monkeypatch.setattr(breach.urllib.request, "urlopen", fake_urlopen)
    assert breach.hibp_checker().check(GOOD) is BreachStatus.NOT_FOUND
    digest = hashlib.sha1(GOOD.encode()).hexdigest().upper()
    assert captured["url"] == f"https://api.pwnedpasswords.com/range/{digest[:5]}"
    assert captured["data"] is None and captured["timeout"] == breach.HIBP_TIMEOUT_SECONDS
    assert captured["headers"].get("Add-padding") == "true"
    sent = captured["url"] + repr(captured["headers"])
    assert GOOD not in sent and digest[5:] not in sent


def test_hibp_fetcher_refuses_anything_but_a_prefix():
    with pytest.raises(ValueError):
        breach.hibp_fetch_range(hashlib.sha1(GOOD.encode()).hexdigest().upper())


def test_breach_check_is_configurable(monkeypatch):
    settings = credentials.get_settings()
    assert settings.BREACHED_PASSWORD_CHECK == "disabled"            # tests never call out
    assert isinstance(credentials.default_breach_checker(), NoBreachCheck)
    monkeypatch.setattr(settings, "BREACHED_PASSWORD_CHECK", "hibp")
    assert isinstance(credentials.default_breach_checker(), RangeLookupChecker)


def test_registration_rejects_breached_and_survives_provider_outage(db, monkeypatch):
    monkeypatch.setattr(credentials, "default_breach_checker", lambda: RangeLookupChecker(RecordingFetcher(breached=(GOOD,))))
    from app.services.identity import RegistrationError
    with pytest.raises(RegistrationError, match="data breach"):
        register_account(db, email=EMAIL, password=GOOD, full_name=NAME)
    monkeypatch.setattr(credentials, "default_breach_checker", lambda: RangeLookupChecker(RecordingFetcher(fail=True)))
    assert register_account(db, email=EMAIL, password=GOOD, full_name=NAME).user is not None
    with pytest.raises(RegistrationError, match="your name"):
        register_account(db, email="other@example.com", password="AshaRao2026!!", full_name=NAME)


# --- Argon2id hashing -----------------------------------------------------------

def test_new_passwords_are_argon2id_and_never_plaintext():
    stored = hash_password(GOOD)
    assert stored.startswith("$argon2id$v=19$") and GOOD not in stored
    assert hash_password(GOOD) != stored                    # salted


def test_argon2_parameters_are_recorded_in_the_hash():
    params = extract_parameters(hash_password(GOOD))
    assert params.type is Type.ID
    assert (params.time_cost, params.memory_cost, params.parallelism) == (2, 19 * 1024, 1)
    assert (params.hash_len, params.salt_len) == (ARGON2_PARAMETERS.hash_len, ARGON2_PARAMETERS.salt_len)
    assert ARGON2_PARAMETERS.memory_cost_kib >= 19 * 1024 and ARGON2_PARAMETERS.time_cost >= 2


def test_correct_password_verifies_incorrect_fails():
    stored = hash_password(GOOD)
    assert verify_and_update(GOOD, stored) == passwords.PasswordCheck(valid=True, replacement_hash=None)
    assert not verify_password(GOOD + " ", stored)
    assert not verify_password(GOOD.upper(), stored)


def test_unicode_is_normalised_consistently():
    composed, decomposed = "café orbit lantern", "café orbit lantern"
    assert verify_password(decomposed, hash_password(composed))


@pytest.mark.parametrize("stored", [
    "", "x", "hash", GOOD, "$argon2id$", "$argon2id$v=19$m=19456,t=2,p=1$garbage", "$argon2i$v=19$m=65536,t=3,p=4$c2FsdHNhbHQ$aGFzaA",
    "$2b$12$tooshort", "$2b$" + "!" * 56, "$1$md5crypt$hash", "pbkdf2_sha256$600000$salt$hash", "$2x$" + "a" * 56,
])
def test_malformed_or_unknown_hash_fails_safely(stored):
    assert verify_and_update(GOOD, stored) == passwords.PasswordCheck(valid=False)


def test_non_string_inputs_fail_safely():
    assert verify_password(None, hash_password(GOOD)) is False
    assert verify_password(GOOD, None) is False


def test_argon2id_with_outdated_parameters_is_upgraded():
    weak = PasswordHasher(time_cost=1, memory_cost=8 * 1024, parallelism=1, type=Type.ID).hash(GOOD)
    result = verify_and_update(GOOD, weak)
    assert result.valid and extract_parameters(result.replacement_hash).memory_cost == 19 * 1024
    assert verify_and_update("wrong password here", weak) == passwords.PasswordCheck(valid=False)


# --- Legacy bcrypt verification and upgrade -------------------------------------

@pytest.mark.parametrize("prefix", ["$2a$", "$2b$", "$2y$"])
def test_existing_bcrypt_password_verifies_and_yields_argon2id(prefix):
    legacy = bcrypt_hash(GOOD, prefix)
    result = verify_and_update(GOOD, legacy)
    assert result.valid and result.replacement_hash.startswith("$argon2id$")
    assert verify_password(GOOD, result.replacement_hash)


def test_incorrect_bcrypt_password_yields_nothing():
    assert verify_and_update("wrong password here", bcrypt_hash(GOOD)) == passwords.PasswordCheck(valid=False)


def test_bcrypt_never_accepts_a_candidate_through_72_byte_truncation():
    original = "t" * 72
    legacy = bcrypt_hash(original)
    assert verify_password(original, legacy)
    assert verify_and_update(original + " and more", legacy) == passwords.PasswordCheck(valid=False)


def test_bcrypt_legacy_password_is_verified_exactly_as_typed():
    # Legacy hashes predate normalisation; the upgrade preserves the password.
    decomposed = "café orbit lantern"
    result = verify_and_update(decomposed, bcrypt_hash(decomposed))
    assert result.valid and verify_password(decomposed, result.replacement_hash)


def test_successful_login_upgrades_bcrypt_to_argon2id(db):
    add_account(db, hashed_password=bcrypt_hash(GOOD))
    assert authenticate(db, EMAIL, GOOD) is not None
    db.commit()
    upgraded = stored_hash(EMAIL)
    assert upgraded.startswith("$argon2id$") and verify_password(GOOD, upgraded)
    assert authenticate(db, EMAIL, GOOD) is not None          # still signs in afterwards


def test_failed_login_does_not_upgrade(db):
    legacy = bcrypt_hash(GOOD)
    add_account(db, hashed_password=legacy)
    assert authenticate(db, EMAIL, "wrong password here") is None
    db.commit()
    assert stored_hash(EMAIL) == legacy


def test_current_argon2id_hash_is_left_unchanged(db):
    current = hash_password(GOOD)
    add_account(db, hashed_password=current)
    assert authenticate(db, EMAIL, GOOD) is not None
    db.commit()
    assert stored_hash(EMAIL) == current


@pytest.mark.parametrize("stored", ["x", "hash", "$2b$12$tooshort"])
def test_malformed_stored_hash_fails_login_and_is_not_touched(db, stored):
    add_account(db, hashed_password=stored)
    assert authenticate(db, EMAIL, GOOD) is None
    db.commit()
    assert stored_hash(EMAIL) == stored


def test_upgrade_never_overwrites_a_concurrently_changed_credential(db):
    legacy = bcrypt_hash(GOOD)
    user = add_account(db, hashed_password=legacy)
    assert user.hashed_password == legacy                  # this request has read the bcrypt hash
    replacement = hash_password("a newer chosen passphrase")
    with Session(engine) as other:                         # e.g. a password change commits meanwhile
        other.execute(update(UserAccount).where(UserAccount.id == user.id).values(hashed_password=replacement))
        other.commit()
    assert verify_user_password(db, user, GOOD) is True   # verified against the hash it had read
    db.commit()
    assert stored_hash(EMAIL) == replacement


def test_migration_needs_no_plaintext_and_touches_only_the_account_that_signs_in(db):
    first, second = bcrypt_hash(GOOD), bcrypt_hash("another long passphrase")
    add_account(db, hashed_password=first)
    add_account(db, hashed_password=second, email="other@example.com")
    assert authenticate(db, EMAIL, GOOD) is not None
    db.commit()
    assert stored_hash(EMAIL).startswith("$argon2id$")
    assert stored_hash("other@example.com") == second      # no bulk migration


def test_upgrade_on_verification_does_not_bypass_lifecycle(db):
    add_account(db, hashed_password=bcrypt_hash(GOOD), status=AccountStatus.SUSPENDED)
    assert authenticate(db, EMAIL, GOOD) is None


def test_login_endpoint_persists_the_upgrade():
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        add_account(session, hashed_password=bcrypt_hash(GOOD))

    def override():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override
    try:
        client = TestClient(app)
        assert client.post("/api/v1/auth/login", json={"email": EMAIL, "password": "wrong password"}).status_code == 401
        assert stored_hash(EMAIL).startswith("$2b$")
        response = client.post("/api/v1/auth/login", json={"email": EMAIL, "password": GOOD})
        assert response.status_code == 200 and response.json()["access_token"]
        assert stored_hash(EMAIL).startswith("$argon2id$")
        assert client.post("/api/v1/auth/login", json={"email": EMAIL, "password": GOOD}).status_code == 200
    finally:
        app.dependency_overrides.clear()


def test_set_password_stores_only_a_hash():
    user = UserAccount(email=EMAIL, full_name=NAME, hashed_password="")
    set_password(user, GOOD)
    assert user.hashed_password.startswith("$argon2id$") and GOOD not in user.hashed_password
