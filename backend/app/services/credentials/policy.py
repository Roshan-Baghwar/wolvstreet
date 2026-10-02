"""Local password policy (architecture D-08, D-21): length, contextual and
common/weak-password rules. Purely local and deterministic; no I/O beyond
reading the bundled blocklist.

No composition rules: any Unicode text of the right length is acceptable
unless it is obviously guessable. Callers pass the canonical (NFKC) form
(``app.services.credentials.assess_new_password`` does), so length is counted
in characters (code points) of the credential actually stored; nothing is
trimmed or truncated.
"""
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Optional

PASSWORD_MIN_LENGTH = 12
PASSWORD_MAX_LENGTH = 128

# Brand terms a password must not be built on. Longest first, so that
# "wolvstreet" is removed before its prefix "wolvs".
CONTEXT_TERMS = ("wolvstreet", "wolvs")

# A password built on a contextual term is rejected when what remains after
# removing every such term is only digits, or shorter than this.
_CONTEXT_MIN_REMAINDER = 6
_CONTEXT_MIN_TERM = 3

_BLOCKLIST_PATH = Path(__file__).with_name("common_passwords.txt")
_LEET = str.maketrans({"0": "o", "1": "l", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s", "!": "i"})
_SEQUENCES = ("1234567890", "abcdefghijklmnopqrstuvwxyz", "qwertyuiopasdfghjklzxcvbnm",
              "qwertzuiopasdfghjklyxcvbnm", "azertyuiopqsdfghjklmwxcvbn", "1qaz2wsx3edc4rfv5tgb6yhn7ujm8ik9ol0p")


class PasswordPolicyViolation(ValueError):
    """The password is not acceptable. The message is safe to show to the
    person choosing it; it never contains the password."""


def _alnum(text: str) -> str:
    return "".join(ch for ch in text.casefold() if ch.isalnum())


@lru_cache(maxsize=1)
def common_passwords() -> frozenset[str]:
    """Bundled blocklist, one casefolded entry per line; ``#`` starts a comment.

    Entries may be base words ("password") as well as whole passwords: a
    candidate is matched with its surrounding digits/symbols removed. Extend
    the file (or replace it with a larger list) without changing this code.
    """
    entries = (line.split("#", 1)[0].strip().casefold() for line in _BLOCKLIST_PATH.read_text("utf-8").splitlines())
    return frozenset(entry for entry in entries if entry)


def _blocklist_forms(password: str) -> set[str]:
    compact = re.sub(r"\s+", "", password.casefold())
    core = re.sub(r"^[\W\d_]+|[\W\d_]+$", "", compact)  # strip leading/trailing digits and symbols
    return {password.casefold(), compact, core, core.translate(_LEET), _alnum(compact)} - {""}


def _is_trivial(password: str) -> bool:
    core = _alnum(password)
    if len(set(password)) <= 2 or len(set(core)) <= 2:  # "aaaaaaaaaaaa", "abababababab", all whitespace
        return True
    if any(core == core[:size] * (len(core) // size) for size in range(1, 5) if core and len(core) % size == 0):
        return True  # a unit of up to four characters repeated: "abcdabcdabcd"
    # Keyboard/alphabet sequences, alone or padded with digits: "asdfghjkl;'", "abcdefgh1234".
    stripped = re.sub(r"^\d+|\d+$", "", core)
    return any(len(c) >= 6 and (c in seq * 3 or c in seq[::-1] * 3) for c in {core, stripped} for seq in _SEQUENCES)


def is_common_password(password: str) -> bool:
    """True for blocklisted, repetitive or keyboard/alphabet-sequence passwords."""
    return _is_trivial(password) or bool(_blocklist_forms(password) & common_passwords())


def _context_terms(email: Optional[str], full_name: Optional[str]) -> list[str]:
    # Same canonical (NFKC) form as the password, so the comparison is symmetric.
    email = unicodedata.normalize("NFKC", email) if email else email
    full_name = unicodedata.normalize("NFKC", full_name) if full_name else full_name
    terms = set(CONTEXT_TERMS)
    if email:
        local, _, domain = email.casefold().partition("@")
        terms.update({_alnum(local), _alnum(domain.split(".")[0])})
        terms.update(_alnum(part) for part in re.split(r"[._+\-]", local))
    if full_name:
        terms.add(_alnum(full_name))
        terms.update(_alnum(part) for part in full_name.split())
    return sorted((term for term in terms if len(term) >= _CONTEXT_MIN_TERM), key=len, reverse=True)


def is_contextual_password(password: str, *, email: Optional[str] = None, full_name: Optional[str] = None) -> bool:
    """True when the password is essentially WOLVSTREET, the email address or
    the person's name, give or take case, spacing, symbols, digits or common
    character substitutions ("W0lv Street 2026!")."""
    terms = _context_terms(email, full_name)
    plain, leet = _alnum(password), _alnum(password.casefold().translate(_LEET))
    for core in (plain, leet):
        if not any(term in core for term in terms):
            continue
        remainder = core
        for term in terms:
            remainder = remainder.replace(term, "")
        if remainder.isdigit() or len(remainder) < _CONTEXT_MIN_REMAINDER:
            return True
    return False


def validate_password_policy(password: str, *, email: Optional[str] = None, full_name: Optional[str] = None) -> None:
    """Raise ``PasswordPolicyViolation`` unless ``password`` meets the local policy."""
    if not isinstance(password, str):
        raise PasswordPolicyViolation("Password is required.")
    if len(password) < PASSWORD_MIN_LENGTH:
        raise PasswordPolicyViolation(f"Password must be at least {PASSWORD_MIN_LENGTH} characters.")
    if len(password) > PASSWORD_MAX_LENGTH:
        raise PasswordPolicyViolation(f"Password must be at most {PASSWORD_MAX_LENGTH} characters.")
    try:
        password.encode("utf-8")
    except UnicodeEncodeError:
        raise PasswordPolicyViolation("Password contains characters that cannot be used.")
    if is_contextual_password(password, email=email, full_name=full_name):
        raise PasswordPolicyViolation("Password must not be based on WOLVSTREET, your email address or your name.")
    if is_common_password(password):
        raise PasswordPolicyViolation("This password is too common or easy to guess. Choose a different one.")
