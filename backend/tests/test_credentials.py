"""Layer 1 password credential foundation (architecture D-08, D-21, D-42):
policy, common/breached-password screening, Argon2id-only hashing, sign-in
verification and the Argon2id parameter upgrade."""
import hashlib
import logging
from pathlib import Path

import pytest
from argon2 import PasswordHasher, Type, extract_parameters
from argon2.exceptions import VerifyMismatchError
from sqlalchemy import update
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.core import passwords
from app.core.deps import get_session
from app.core.passwords import ARGON2_PARAMETERS, hash_password, verify_and_update, verify_password
from app.main import app
from app.models import AccountStatus, AuthSession, UserAccount
from app.services import credentials
from app.services.auth_sessions import SessionNotCreated
from app.services.credentials import PasswordRejected, assess_new_password, set_password, stage_credential_upgrade
from app.services.credentials import breach
from app.services.credentials.breach import BreachStatus, NoBreachCheck, RangeLookupChecker
from app.services.credentials.policy import (
    PasswordPolicyViolation,
    common_passwords,
    is_common_password,
    is_contextual_password,
    validate_password_policy,
)
from app.services.identity import (
    EmailVerificationRequired,
    LoginRefused,
    RegistrationOutcome,
    apply_registration,
    establish_session,
    prepare_registration,
    verify_login,
)
from tests.auth_helpers import app_client, login

GOOD = "tulip orbit canyon lantern"
EMAIL, NAME = "asha.rao@example.com", "Asha Rao"

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)


@pytest.fixture
def db():
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


# Genuine bcrypt hashes (cost 4) of GOOD, from before D-42. bcrypt is not a
# credential format any more: these must never authenticate.
BCRYPT_HASHES_OF_GOOD = (
    "$2a$04$LK4.4p5CDT05aMZ7rPJqg.YfW2H5xuSvxPlCAHPuCuo7aFxffH3lW",
    "$2b$04$q0YwcRMVUBn8KOjZD8JQIeXv4Q/9Sf3Gz4TBxwyTLnqLj24a.NTrW",
    "$2y$04$R5s0nfpI0mA4hM33Zuqvae0KcQqXBO5VxRt98hXoS7F./S.YC6Q9G",
)
WEAK_HASHER = PasswordHasher(time_cost=1, memory_cost=8 * 1024, parallelism=1, type=Type.ID)


def sign_in(session: Session, email: str, password: str):
    """The login route's two steps, committing like it does."""
    issued = establish_session(session, verify_login(session, email, password))
    session.commit()
    return issued


def refused(session: Session, email: str, password: str) -> bool:
    try:
        verify_login(session, email, password)
    except LoginRefused:
        return True
    return False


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
    settings = credentials.get_settings()

    def register_account(**fields):
        return prepare_registration(accepted_terms_of_service_version=settings.TERMS_OF_SERVICE_VERSION,
                                    accepted_privacy_policy_version=settings.PRIVACY_POLICY_VERSION, **fields)

    monkeypatch.setattr(credentials, "default_breach_checker", lambda: RangeLookupChecker(RecordingFetcher(breached=(GOOD,))))
    from app.services.identity import RegistrationError
    with pytest.raises(RegistrationError, match="data breach"):
        register_account(email=EMAIL, password=GOOD, full_name=NAME)
    monkeypatch.setattr(credentials, "default_breach_checker", lambda: RangeLookupChecker(RecordingFetcher(fail=True)))
    assert apply_registration(db, register_account(email=EMAIL, password=GOOD, full_name=NAME)) == \
        RegistrationOutcome.CREATED
    with pytest.raises(RegistrationError, match="your name"):
        register_account(email="other@example.com", password="AshaRao2026!!", full_name=NAME)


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


# --- No bcrypt (D-42) ----------------------------------------------------------

@pytest.mark.parametrize("stored", BCRYPT_HASHES_OF_GOOD)
def test_bcrypt_hashes_never_verify_even_with_the_right_password(stored):
    assert verify_and_update(GOOD, stored) == passwords.PasswordCheck(valid=False)
    assert passwords.verify_for_authentication(GOOD, stored).valid is False


@pytest.mark.parametrize("stored", BCRYPT_HASHES_OF_GOOD)
def test_a_stored_bcrypt_hash_cannot_sign_in_and_is_never_rewritten(db, stored):
    add_account(db, hashed_password=stored)
    assert refused(db, EMAIL, GOOD)
    assert stored_hash(EMAIL) == stored          # no migration path: the value is simply not a credential


def test_no_bcrypt_support_remains_in_the_password_module():
    source = Path(passwords.__file__).read_text(encoding="utf-8").lower()
    assert "bcrypt" not in source and "$2b$" not in source and "legacy" not in source
    assert not hasattr(passwords, "LEGACY_BCRYPT_ROUNDS") and not hasattr(passwords, "_DUMMY_BCRYPT")


# --- Sign-in verification and the Argon2id parameter upgrade ---------------------

def test_outdated_argon2id_parameters_are_upgraded_by_a_successful_sign_in(db):
    add_account(db, hashed_password=WEAK_HASHER.hash(GOOD))
    issued = sign_in(db, EMAIL, GOOD)
    upgraded = stored_hash(EMAIL)
    assert extract_parameters(upgraded).memory_cost == 19 * 1024 and verify_password(GOOD, upgraded)
    with Session(engine) as session:
        assert session.get(AuthSession, issued.session_id) is not None
    sign_in(db, EMAIL, GOOD)
    assert stored_hash(EMAIL) == upgraded           # no further rewrites


def test_failed_sign_in_does_not_upgrade(db):
    weak = WEAK_HASHER.hash(GOOD)
    add_account(db, hashed_password=weak)
    assert refused(db, EMAIL, "wrong password here")
    assert stored_hash(EMAIL) == weak


def test_current_argon2id_hash_is_left_unchanged(db):
    current = hash_password(GOOD)
    add_account(db, hashed_password=current)
    sign_in(db, EMAIL, GOOD)
    assert stored_hash(EMAIL) == current


@pytest.mark.parametrize("stored", ["x", "hash", "$2b$12$tooshort", "$argon2id$v=19$m=19456,t=2,p=1$garbage"])
def test_malformed_stored_hash_fails_sign_in_and_is_not_touched(db, stored):
    add_account(db, hashed_password=stored)
    assert refused(db, EMAIL, GOOD)
    assert stored_hash(EMAIL) == stored


def test_upgrade_never_overwrites_a_concurrently_changed_credential(db):
    user = add_account(db, hashed_password=WEAK_HASHER.hash(GOOD))
    user_id = user.id
    verified = verify_login(db, EMAIL, GOOD)           # verified against the hash it had read
    assert verified.replacement_hash is not None
    replacement = hash_password("a newer chosen passphrase")
    with Session(engine) as other:                     # e.g. a password change commits meanwhile
        other.execute(update(UserAccount).where(UserAccount.id == user_id).values(hashed_password=replacement))
        other.commit()
    with pytest.raises(SessionNotCreated):             # the credential is no longer the one verified
        establish_session(db, verified)
    db.rollback()
    assert stored_hash(EMAIL) == replacement


def test_stage_credential_upgrade_applies_only_to_the_verified_hash(db):
    user = add_account(db, hashed_password=hash_password(GOOD))
    user_id, stored, newer = user.id, user.hashed_password, hash_password(GOOD)
    assert stage_credential_upgrade(db, user_id, verified_hash=stored, replacement_hash=None) == stored
    assert stage_credential_upgrade(db, user_id, verified_hash="not-the-stored-hash",
                                    replacement_hash=newer) == "not-the-stored-hash"
    assert stage_credential_upgrade(db, user_id, verified_hash=stored, replacement_hash=newer) == newer
    db.commit()
    assert stored_hash(EMAIL) == newer


@pytest.mark.parametrize("status", [AccountStatus.SUSPENDED, AccountStatus.DEACTIVATED])
def test_upgrade_on_verification_does_not_bypass_lifecycle(db, status):
    weak = WEAK_HASHER.hash(GOOD)
    add_account(db, hashed_password=weak, status=status)
    assert refused(db, EMAIL, GOOD)
    assert stored_hash(EMAIL) == weak


def test_pending_identity_with_the_correct_password_must_verify_its_email(db):
    add_account(db, hashed_password=hash_password(GOOD), status=AccountStatus.PENDING_VERIFICATION)
    with pytest.raises(EmailVerificationRequired):
        verify_login(db, EMAIL, GOOD)
    assert refused(db, EMAIL, "wrong password here")   # a wrong password stays the generic failure


def test_argon2id_runs_with_no_transaction_open(db, monkeypatch):
    add_account(db, hashed_password=hash_password(GOOD))
    seen = []
    real = credentials.verify_for_authentication

    def spy(password, stored):
        seen.append(db.in_transaction())
        return real(password, stored)

    monkeypatch.setattr(credentials, "verify_for_authentication", spy)
    verify_login(db, EMAIL, GOOD)
    assert refused(db, "nobody@example.com", GOOD)
    assert seen == [False, False]


def test_login_endpoint_persists_the_upgrade():
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        add_account(session, hashed_password=WEAK_HASHER.hash(GOOD))

    def override():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override
    try:
        client = app_client()
        assert login(client, EMAIL, "wrong password").status_code == 401
        assert extract_parameters(stored_hash(EMAIL)).memory_cost == 8 * 1024
        assert login(client, EMAIL, GOOD).status_code == 204
        assert extract_parameters(stored_hash(EMAIL)).memory_cost == 19 * 1024
        assert login(client, EMAIL, GOOD).status_code == 204
    finally:
        app.dependency_overrides.clear()


def test_set_password_stores_only_a_hash():
    user = UserAccount(email=EMAIL, full_name=NAME, hashed_password="")
    set_password(user, GOOD)
    assert user.hashed_password.startswith("$argon2id$") and GOOD not in user.hashed_password


# --- Canonical representation (NFKC) across the new-password pipeline ----------
#
# submitted -> canonical (NFKC) -> policy -> breach check -> Argon2id; sign-in
# verifies the canonical form too.

FULLWIDTH_GOOD = "ｔｕｌｉｐ ｏｒｂｉｔ ｃａｎｙｏｎ ｌａｎｔｅｒｎ"   # NFKC -> GOOD
CAFE_NFC, CAFE_NFD = "café orbit lantern", "café orbit lantern"


def sha1_upper(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest().upper()


def test_canonical_form_is_nfkc_and_idempotent():
    assert passwords.canonical_password(FULLWIDTH_GOOD) == GOOD
    assert passwords.canonical_password(CAFE_NFD) == CAFE_NFC
    assert passwords.canonical_password(passwords.canonical_password(FULLWIDTH_GOOD)) == GOOD


@pytest.mark.parametrize("submitted, canonical", [(FULLWIDTH_GOOD, GOOD), (CAFE_NFD, CAFE_NFC)])
def test_breach_check_sees_the_canonical_form(submitted, canonical):
    fetcher = RecordingFetcher(breached=(canonical,))      # the corpus holds the canonical spelling
    with pytest.raises(PasswordRejected, match="data breach"):
        assess_new_password(submitted, breach_checker=RangeLookupChecker(fetcher))
    assert fetcher.sent == [sha1_upper(canonical)[:5]]


def test_breach_lookup_never_uses_the_raw_submitted_form():
    seen = []

    class Spy:
        def check(self, password):
            seen.append(password)
            return BreachStatus.NOT_FOUND

    assess_new_password(FULLWIDTH_GOOD, breach_checker=Spy())
    assert seen == [GOOD]


def test_canonical_breach_lookup_discloses_only_the_prefix(caplog):
    caplog.set_level(logging.DEBUG)
    fetcher = RecordingFetcher()
    assess_new_password(FULLWIDTH_GOOD, breach_checker=RangeLookupChecker(fetcher))
    digest = sha1_upper(GOOD)
    assert fetcher.sent == [digest[:5]] and all(len(prefix) == 5 for prefix in fetcher.sent)
    for secret in (GOOD, FULLWIDTH_GOOD, digest, digest[5:], sha1_upper(FULLWIDTH_GOOD)):
        assert all(secret not in sent for sent in fetcher.sent) and secret not in caplog.text


def test_canonical_breach_check_fails_open_and_local_policy_stays_authoritative():
    down = RangeLookupChecker(RecordingFetcher(fail=True))
    assess_new_password(FULLWIDTH_GOOD, breach_checker=down)
    with pytest.raises(PasswordRejected, match="too common"):
        assess_new_password("ｐａｓｓｗｏｒｄ１２３４", breach_checker=down)          # fullwidth "password1234"
    with pytest.raises(PasswordRejected, match="WOLVSTREET"):
        assess_new_password("ＷＯＬＶＳＴＲＥＥＴ２０２６", breach_checker=down)


def test_policy_length_is_measured_on_the_canonical_form():
    eleven = "café orbit!"                         # 12 code points submitted, 11 canonical
    assert len(eleven) == 12 and len(passwords.canonical_password(eleven)) == 11
    with pytest.raises(PasswordRejected, match="at least 12"):
        assess_new_password(eleven)
    fits = ("café " + "tulip orbit canyon lantern " * 5)[:129]  # 129 submitted, 128 canonical
    assert len(fits) == 129 and len(passwords.canonical_password(fits)) == 128
    assess_new_password(fits)
    expands = "㎏" + "tulip orbit canyon lantern " * 5                # "㎏" -> "kg": canonical grows
    expands = expands[:128]
    assert len(expands) == 128 and len(passwords.canonical_password(expands)) == 129
    with pytest.raises(PasswordRejected, match="at most 128"):          # refused, never truncated
        assess_new_password(expands)


def test_contextual_check_compares_canonical_forms():
    with pytest.raises(PasswordRejected, match="your name"):
        assess_new_password("ＡｓｈａＲａｏ２０２６！！", email=EMAIL, full_name=NAME)
    with pytest.raises(PasswordRejected, match="your name"):
        assess_new_password("AshaRao2026!!", email=EMAIL, full_name="Ａｓｈａ Ｒａｏ")


def test_assessed_and_stored_credential_is_the_canonical_form():
    assess_new_password(FULLWIDTH_GOOD)
    user = UserAccount(email=EMAIL, full_name=NAME, hashed_password="")
    set_password(user, FULLWIDTH_GOOD)
    reference = PasswordHasher().verify(user.hashed_password, GOOD.encode())  # hash of the canonical bytes
    assert reference is True
    assert verify_password(FULLWIDTH_GOOD, user.hashed_password) and verify_password(GOOD, user.hashed_password)


@pytest.mark.parametrize("stored", ["x", "$argon2id$v=19$garbage", "$2b$" + "!" * 56])
def test_malformed_hashes_fail_safely_for_unicode_input(stored):
    for candidate in (FULLWIDTH_GOOD, CAFE_NFD, "tulip \ud800 orbit"):
        assert verify_and_update(candidate, stored) == passwords.PasswordCheck(valid=False)


def test_unknown_account_verification_handles_unicode_input_safely(db):
    for candidate in (FULLWIDTH_GOOD, CAFE_NFD, "tulip \ud800 orbit"):
        assert refused(db, "nobody@example.com", candidate)


def test_any_unicode_spelling_of_the_password_signs_in(db):
    add_account(db, hashed_password=hash_password(CAFE_NFD))
    sign_in(db, EMAIL, CAFE_NFC)
    sign_in(db, EMAIL, CAFE_NFD)


# --- Failed-verification timing equalisation ------------------------------------
#
# Every failed sign-in performs exactly one Argon2id verification -- real
# against the stored hash, or a dummy when nothing real could run -- so timing
# does not reveal whether the account exists. The spy wraps the real hasher
# (so the work is still done) and records only computations that completed:
# a stored value rejected before hashing is not work.

@pytest.fixture
def primitives(monkeypatch):
    calls = []
    real_hasher = passwords._hasher

    class HasherSpy:  # PasswordHasher has __slots__, so wrap rather than patch it
        def __getattr__(self, name):
            return getattr(real_hasher, name)

        def verify(self, stored, password):
            label = ("argon2id", "dummy" if stored == passwords._DUMMY_ARGON2 else "real")
            try:
                result = real_hasher.verify(stored, password)
            except VerifyMismatchError:
                calls.append(label)  # computed, did not match
                raise
            calls.append(label)
            return result

    monkeypatch.setattr(passwords, "_hasher", HasherSpy())
    return calls


WRONG = "definitely not the password"


def test_unknown_account_runs_one_dummy_argon2id(db, primitives):
    assert refused(db, "nobody@example.com", WRONG)
    assert primitives == [("argon2id", "dummy")]


def test_argon2id_account_wrong_password_runs_the_real_argon2id_only(db, primitives):
    add_account(db, hashed_password=hash_password(GOOD))
    assert refused(db, EMAIL, WRONG)
    assert primitives == [("argon2id", "real")]


@pytest.mark.parametrize("stored", ["x", "hash", "$1$md5crypt$hash", *BCRYPT_HASHES_OF_GOOD,
                                    "$argon2id$v=19$m=19456,t=2,p=1$garbage"])
def test_placeholder_unknown_or_malformed_formats_run_the_dummy(db, primitives, stored):
    add_account(db, hashed_password=stored)
    assert refused(db, EMAIL, GOOD)
    assert primitives == [("argon2id", "dummy")]


@pytest.mark.parametrize("candidate", [
    WRONG, "café orbit lantern", "ｗｒｏｎｇ ｐａｓｓｗｏｒｄ", "wr\x00ong password", "y" * 73, "y" * 1000,
    "tulip \ud800 orbit",   # unencodable: the dummy runs, on every path
])
def test_failure_work_is_identical_whatever_is_stored(db, primitives, candidate):
    add_account(db, hashed_password=hash_password(GOOD), email="argon@example.com")
    add_account(db, hashed_password=BCRYPT_HASHES_OF_GOOD[1], email="bcrypt@example.com")
    add_account(db, hashed_password="x", email="placeholder@example.com")
    for email in ("nobody@example.com", "argon@example.com", "bcrypt@example.com", "placeholder@example.com"):
        primitives.clear()
        assert refused(db, email, candidate)
        assert [kind for kind, _ in primitives] == ["argon2id"], email


def test_successful_sign_in_does_no_dummy_work(db, primitives):
    current = hash_password(GOOD)
    add_account(db, hashed_password=current)
    sign_in(db, EMAIL, GOOD)
    assert primitives == [("argon2id", "real")]
    assert stored_hash(EMAIL) == current


def test_dummy_hash_matches_the_cost_of_real_hashes():
    assert extract_parameters(passwords._DUMMY_ARGON2) == extract_parameters(hash_password(GOOD))


def test_equalisation_never_raises_for_hostile_input():
    for candidate in (None, "", "tulip \ud800 orbit", "x" * 10_000, "nul\x00byte"):
        for stored in (None, "x", "$2b$" + "!" * 56, BCRYPT_HASHES_OF_GOOD[0], hash_password(GOOD)):
            assert passwords.verify_for_authentication(candidate, stored).valid is False


def test_failed_logins_are_indistinguishable_in_response():
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        add_account(session, hashed_password=hash_password(GOOD), email="argon@example.com")
        add_account(session, hashed_password=BCRYPT_HASHES_OF_GOOD[1], email="bcrypt@example.com")

    def override():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override
    try:
        client = app_client()
        responses = [login(client, email, password) for email, password in
                     (("nobody@example.com", WRONG), ("argon@example.com", WRONG), ("bcrypt@example.com", GOOD))]
        assert {(r.status_code, r.text) for r in responses} == {
            (401, '{"detail":{"code":"invalid_credentials","message":"Incorrect email or password."}}')}
        assert stored_hash("bcrypt@example.com") == BCRYPT_HASHES_OF_GOOD[1]
    finally:
        app.dependency_overrides.clear()
