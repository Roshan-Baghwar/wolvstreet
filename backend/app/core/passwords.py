"""Password hashing and verification (architecture D-08, D-21, D-42).

Credentials are Argon2id PHC strings, which record their own parameters, so
the cost can be raised later: a successful verification against a hash made
with older parameters yields a replacement hash. Argon2id is the only
password hashing scheme: anything else that is stored -- including
placeholder values such as ``"x"`` -- simply fails to verify.

A failed verification can be made to cost the same whatever was stored
(``verify_for_authentication``), so that timing does not reveal whether an
account exists.

This module only hashes and verifies. Whether a password is acceptable is
decided by ``app.services.credentials``.
"""
import secrets
import unicodedata
from dataclasses import dataclass
from typing import Optional

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError


@dataclass(frozen=True)
class Argon2Parameters:
    time_cost: int
    memory_cost_kib: int
    parallelism: int
    hash_len: int = 32
    salt_len: int = 16


# Initial production baseline (OWASP Password Storage minimum for Argon2id:
# 19 MiB, 2 iterations, 1 lane). Revisit after benchmarking the deployment
# host, remembering that memory is multiplied by concurrent logins. Raising
# these upgrades existing hashes on their next successful verification.
ARGON2_PARAMETERS = Argon2Parameters(time_cost=2, memory_cost_kib=19 * 1024, parallelism=1)

_ARGON2_PREFIX = "$argon2id$"

_hasher = PasswordHasher(
    time_cost=ARGON2_PARAMETERS.time_cost,
    memory_cost=ARGON2_PARAMETERS.memory_cost_kib,
    parallelism=ARGON2_PARAMETERS.parallelism,
    hash_len=ARGON2_PARAMETERS.hash_len,
    salt_len=ARGON2_PARAMETERS.salt_len,
    type=Type.ID,
)


def canonical_password(password: str) -> str:
    """The one canonical representation of a password: Unicode NFKC (NIST SP
    800-63B), so the same password typed on different devices or keyboards is
    the same credential. Nothing is trimmed or truncated, and the form is
    idempotent. Policy, breach screening, hashing and verification all operate
    on it."""
    return unicodedata.normalize("NFKC", password)


def _encoded(password: str) -> Optional[bytes]:
    try:
        return password.encode("utf-8")
    except UnicodeEncodeError:  # lone surrogates cannot be a stored password
        return None


def hash_password(password: str) -> str:
    """Argon2id PHC string for ``password`` (salted; never reversible)."""
    encoded = _encoded(canonical_password(password))
    if encoded is None:
        raise ValueError("Password is not valid Unicode text.")
    return _hasher.hash(encoded)


@dataclass(frozen=True)
class PasswordCheck:
    """Outcome of ``verify_and_update``.

    ``replacement_hash`` is set only when ``valid`` and the stored hash was
    made with outdated Argon2id parameters and should be replaced.
    """

    valid: bool
    replacement_hash: Optional[str] = None


_INVALID = PasswordCheck(valid=False)


def _verify(password: str, stored_hash: Optional[str]) -> tuple[PasswordCheck, bool]:
    """Outcome, and whether Argon2id actually ran (computed a hash). A refusal
    before hashing -- a non-string or unencodable candidate, or a stored value
    that is not an Argon2id hash -- did no work, which equalisation makes up for."""
    if not isinstance(password, str) or not isinstance(stored_hash, str) or not stored_hash.startswith(_ARGON2_PREFIX):
        return _INVALID, False
    encoded = _encoded(canonical_password(password))
    if encoded is None:
        return _INVALID, False
    try:
        _hasher.verify(stored_hash, encoded)
    except VerifyMismatchError:
        return _INVALID, True
    except (VerificationError, InvalidHashError):  # malformed stored value: rejected before hashing
        return _INVALID, False
    replacement = _hasher.hash(encoded) if _hasher.check_needs_rehash(stored_hash) else None
    return PasswordCheck(valid=True, replacement_hash=replacement), True


def verify_and_update(password: str, stored_hash: str) -> PasswordCheck:
    """Verify ``password`` against an Argon2id ``stored_hash``.

    Never raises for a malformed or unknown stored value; it fails to verify.
    """
    return _verify(password, stored_hash)[0]


def verify_password(password: str, stored_hash: str) -> bool:
    return verify_and_update(password, stored_hash).valid


# --- Failed-verification timing equalisation ------------------------------------
#
# Every failed sign-in performs exactly one Argon2id computation, whatever (if
# anything) the account really has: the real one when Argon2id actually ran
# against the stored hash (wrong password), otherwise a dummy one (unknown
# account, placeholder or malformed hash, unencodable candidate). The dummy
# uses the current parameters against a random secret no candidate can match.
# Successful verification adds nothing: it already proves the caller knows
# the password.

_DUMMY_ARGON2 = _hasher.hash(secrets.token_hex(32).encode())


def _dummy_argon2(password: object) -> None:
    candidate = _encoded(canonical_password(password)) if isinstance(password, str) else None
    try:
        _hasher.verify(_DUMMY_ARGON2, candidate or b"")
    except VerificationError:
        pass


def verify_for_authentication(password: str, stored_hash: Optional[str]) -> PasswordCheck:
    """``verify_and_update`` for sign-in: a failure -- including for an
    account that does not exist (``stored_hash=None``) -- always costs one
    Argon2id computation."""
    check, ran = _verify(password, stored_hash)
    if not check.valid and not ran:
        _dummy_argon2(password)
    return check
