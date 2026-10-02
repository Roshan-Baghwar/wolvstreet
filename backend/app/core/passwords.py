"""Password hashing and verification (architecture D-08, D-21).

New credentials are stored as Argon2id PHC strings, which record their own
parameters, so the cost can be raised later: a successful verification
against a hash made with older parameters yields a replacement hash.

Hashes made before Argon2id (bcrypt, ``$2a$``/``$2b$``/``$2y$``) are still
verified, and a successful verification yields an Argon2id replacement. No
other format is accepted: anything else -- including placeholder values such
as ``"x"`` -- simply fails to verify.

A failed verification can be made to cost the same whatever was stored
(``verify_for_authentication``), so that timing does not reveal whether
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


# Each real verifier returns its outcome and whether its primitive actually
# ran (computed a hash). A refusal before the primitive -- an unencodable or
# over-length candidate, or a stored value the primitive rejects at once --
# did no work, which equalisation must make up for.

def _verify_argon2(password: str, stored: str) -> tuple[PasswordCheck, bool]:
    encoded = _encoded(canonical_password(password))
    if encoded is None:
        return _INVALID, False
    try:
        _hasher.verify(stored, encoded)
    except VerifyMismatchError:
        return _INVALID, True
    except (VerificationError, InvalidHashError):  # malformed stored value: rejected before hashing
        return _INVALID, False
    return PasswordCheck(valid=True, replacement_hash=_hasher.hash(encoded) if _hasher.check_needs_rehash(stored) else None), True


def _verify_bcrypt(password: str, stored: str) -> tuple[PasswordCheck, bool]:
    # Legacy hashes were made from the password exactly as typed, before
    # canonicalisation existed, and only for passwords of at most 72 bytes. A
    # longer candidate could only match through bcrypt's truncation; accepting
    # it would then re-hash a *different* password under Argon2id.
    encoded = _encoded(password)
    if encoded is None or len(encoded) > _BCRYPT_MAX_BYTES:
        return _INVALID, False
    try:
        valid = bcrypt.checkpw(encoded, stored.encode("ascii"))
    except (ValueError, TypeError, UnicodeEncodeError):  # malformed stored value: rejected before hashing
        return _INVALID, False
    if not valid:
        return _INVALID, True
    # Canonicalisation happens only here, at the upgrade boundary: the
    # replacement is the Argon2id hash of the canonical form, which is what
    # every later Argon2id verification of the same typed password computes.
    return PasswordCheck(valid=True, replacement_hash=hash_password(password)), True


def _verify(password: str, stored_hash: Optional[str]) -> tuple[PasswordCheck, Optional[str]]:
    """Outcome, and the format whose primitive actually ran (None if none did)."""
    if not isinstance(password, str):
        return _INVALID, None
    stored_format = _hash_format(stored_hash)
    if stored_format == "argon2id":
        check, ran = _verify_argon2(password, stored_hash)
    elif stored_format == "bcrypt":
        check, ran = _verify_bcrypt(password, stored_hash)
    else:
        return _INVALID, None
    return check, stored_format if ran else None


def verify_and_update(password: str, stored_hash: str) -> PasswordCheck:
    """Verify ``password`` against ``stored_hash`` of any supported format.

    Never raises for a malformed or unknown stored value; it fails to verify.
    """
    return _verify(password, stored_hash)[0]


def verify_password(password: str, stored_hash: str) -> bool:
    return verify_and_update(password, stored_hash).valid


# --- Failed-verification timing equalisation ------------------------------------
#
# Every failed sign-in performs exactly one Argon2id and one bcrypt
# computation, whatever (if anything) the account really has:
#
#   stored credential                          real primitive   dummy primitive(s)
#   none (unknown account)                     -                Argon2id + bcrypt
#   Argon2id, wrong password                   Argon2id         bcrypt
#   bcrypt, wrong password (<= 72 bytes)       bcrypt           Argon2id
#   bcrypt, candidate refused (> 72 bytes,
#     unencodable) or malformed bcrypt hash    -                Argon2id + bcrypt
#   malformed Argon2id / unknown / placeholder -                Argon2id + bcrypt
#
# A dummy is owed for every format whose primitive did not *actually run*,
# not merely for every format that is not stored. Dummies always run: they
# use the current Argon2id parameters and the legacy bcrypt cost, against a
# random secret no candidate can match, so their input only needs to be
# well-formed (it is clipped to 72 bytes for bcrypt; that cannot produce a
# success because the result is discarded). Successful verification adds
# nothing: it already proves the caller knows the password. Once no bcrypt
# hashes remain, legacy verification and its dummy can be removed together.

_DUMMY_SECRET = secrets.token_hex(32)
_DUMMY_ARGON2 = _hasher.hash(_DUMMY_SECRET.encode())
_DUMMY_BCRYPT = bcrypt.hashpw(_DUMMY_SECRET.encode(), bcrypt.gensalt(rounds=LEGACY_BCRYPT_ROUNDS)).decode("ascii")


def _dummy_input(password: object, *, canonical: bool) -> bytes:
    if not isinstance(password, str):
        return b""
    return _encoded(canonical_password(password) if canonical else password) or b""


def _dummy_argon2(password: object) -> None:
    try:
        _hasher.verify(_DUMMY_ARGON2, _dummy_input(password, canonical=True))
    except VerificationError:
        pass


def _dummy_bcrypt(password: object) -> None:
    bcrypt.checkpw(_dummy_input(password, canonical=False)[:_BCRYPT_MAX_BYTES], _DUMMY_BCRYPT.encode("ascii"))


def verify_for_authentication(password: str, stored_hash: Optional[str]) -> PasswordCheck:
    """``verify_and_update`` for sign-in: a failure -- including for an
    account that does not exist (``stored_hash=None``) -- always costs one
    Argon2id and one bcrypt computation."""
    check, ran = _verify(password, stored_hash)
    if not check.valid:
        if ran != "argon2id":
            _dummy_argon2(password)
        if ran != "bcrypt":
            _dummy_bcrypt(password)
    return check
