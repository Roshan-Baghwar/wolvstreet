"""Password hashing and verification (architecture D-08, D-21).

New credentials are stored as Argon2id PHC strings, which record their own
parameters, so the cost can be raised later: a successful verification
against a hash made with older parameters yields a replacement hash.

Hashes made before Argon2id (bcrypt, ``$2a$``/``$2b$``/``$2y$``) are still
verified, and a successful verification yields an Argon2id replacement. No
other format is accepted: anything else -- including placeholder values such
as ``"x"`` -- simply fails to verify.

A failed verification can be made to cost the same whatever was stored
(``equalise_failed_verification``), so that timing does not reveal whether
an account exists or which hash format it has.

This module only hashes and verifies. Whether a password is acceptable is
decided by ``app.services.credentials``.
"""
import secrets
import unicodedata
from dataclasses import dataclass
from typing import Optional

import bcrypt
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
_BCRYPT_PREFIXES = ("$2a$", "$2b$", "$2y$")
_BCRYPT_MAX_BYTES = 72  # bcrypt ignores anything longer
# Cost of every legacy hash: passlib's bcrypt default, used until Argon2id.
LEGACY_BCRYPT_ROUNDS = 12

_hasher = PasswordHasher(
    time_cost=ARGON2_PARAMETERS.time_cost,
    memory_cost=ARGON2_PARAMETERS.memory_cost_kib,
    parallelism=ARGON2_PARAMETERS.parallelism,
    hash_len=ARGON2_PARAMETERS.hash_len,
    salt_len=ARGON2_PARAMETERS.salt_len,
    type=Type.ID,
)


def _hash_format(stored_hash: object) -> Optional[str]:
    if not isinstance(stored_hash, str):
        return None
    if stored_hash.startswith(_ARGON2_PREFIX):
        return "argon2id"
    if stored_hash.startswith(_BCRYPT_PREFIXES) and len(stored_hash) == 60:
        return "bcrypt"
    return None


def canonical_password(password: str) -> str:
    """The one canonical representation of an Argon2id-era password: Unicode
    NFKC (NIST SP 800-63B), so the same password typed on different devices
    or keyboards is the same credential. Nothing is trimmed or truncated, and
    the form is idempotent. Policy, breach screening, hashing and Argon2id
    verification all operate on it; legacy bcrypt verification does not."""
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

    ``replacement_hash`` is set only when ``valid`` and the stored hash should
    be replaced: it is bcrypt, or Argon2id with outdated parameters.
    """

    valid: bool
    replacement_hash: Optional[str] = None


_INVALID = PasswordCheck(valid=False)


def _verify_argon2(password: str, stored: str) -> PasswordCheck:
    encoded = _encoded(canonical_password(password))
    if encoded is None:
        return _INVALID
    try:
        _hasher.verify(stored, encoded)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return _INVALID
    return PasswordCheck(valid=True, replacement_hash=_hasher.hash(encoded) if _hasher.check_needs_rehash(stored) else None)


def _verify_bcrypt(password: str, stored: str) -> PasswordCheck:
    # Legacy hashes were made from the password exactly as typed, before
    # canonicalisation existed, and only for passwords of at most 72 bytes. A
    # longer candidate could only match through bcrypt's truncation; accepting
    # it would then re-hash a *different* password under Argon2id.
    encoded = _encoded(password)
    if encoded is None or len(encoded) > _BCRYPT_MAX_BYTES:
        return _INVALID
    try:
        valid = bcrypt.checkpw(encoded, stored.encode("ascii"))
    except (ValueError, TypeError, UnicodeEncodeError):
        return _INVALID
    # Canonicalisation happens only here, at the upgrade boundary: the
    # replacement is the Argon2id hash of the canonical form, which is what
    # every later Argon2id verification of the same typed password computes.
    return PasswordCheck(valid=True, replacement_hash=hash_password(password)) if valid else _INVALID


def verify_and_update(password: str, stored_hash: str) -> PasswordCheck:
    """Verify ``password`` against ``stored_hash`` of any supported format.

    Never raises for a malformed or unknown stored value; it fails to verify.
    """
    if not isinstance(password, str):
        return _INVALID
    stored_format = _hash_format(stored_hash)
    if stored_format == "argon2id":
        return _verify_argon2(password, stored_hash)
    if stored_format == "bcrypt":
        return _verify_bcrypt(password, stored_hash)
    return _INVALID


def verify_password(password: str, stored_hash: str) -> bool:
    return verify_and_update(password, stored_hash).valid


# --- Failed-verification timing equalisation ------------------------------------
#
# Every failed sign-in performs exactly one Argon2id and one bcrypt
# verification, whichever (if any) the account really has:
#
#   stored credential        real verification    dummy verification(s)
#   none (unknown account)   -                    Argon2id + bcrypt
#   Argon2id                 Argon2id             bcrypt
#   bcrypt (legacy)          bcrypt               Argon2id
#   malformed / placeholder  -                    Argon2id + bcrypt
#
# The dummies go through the same functions, current Argon2id parameters and
# legacy bcrypt cost as real hashes, and use a random secret no candidate can
# match. Successful verification adds nothing: it already proves the caller
# knows the password. Once no bcrypt hashes remain, legacy verification and
# its dummy can be removed together.

_DUMMY_SECRET = secrets.token_hex(32)
_DUMMY_ARGON2 = _hasher.hash(_DUMMY_SECRET.encode())
_DUMMY_BCRYPT = bcrypt.hashpw(_DUMMY_SECRET.encode(), bcrypt.gensalt(rounds=LEGACY_BCRYPT_ROUNDS)).decode("ascii")


def equalise_failed_verification(password: str, stored_hash: Optional[str] = None) -> None:
    """After a failed ``verify_and_update(password, stored_hash)`` -- or for an
    account that does not exist (``stored_hash=None``) -- run the dummy
    verification for each supported format that was not really verified."""
    candidate = password if isinstance(password, str) else ""
    stored_format = _hash_format(stored_hash)
    if stored_format != "argon2id":
        _verify_argon2(candidate, _DUMMY_ARGON2)
    if stored_format != "bcrypt":
        _verify_bcrypt(candidate, _DUMMY_BCRYPT)
