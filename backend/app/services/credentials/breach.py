"""Breached-password screening by k-anonymity range lookup (architecture D-21).

Callers pass the canonical (NFKC) password -- the representation that is
hashed and stored (``assess_new_password`` does). It is hashed with SHA-1
locally; only the first five hexadecimal characters of that digest leave the
process. The provider answers with every known suffix sharing the prefix,
and the match is made here. The password, the full digest and the suffix are
never sent or logged.

Screening is fail-open with respect to the provider: if it cannot be reached
or answers unexpectedly, the result is ``UNAVAILABLE`` and the caller carries
on with the local policy, which remains authoritative. The lookup is a
replaceable ``BreachedPasswordChecker``; tests use a fake.
"""
import enum
import hashlib
import logging
import urllib.error
import urllib.request
from typing import Callable, Protocol

logger = logging.getLogger("wolvstreet.credentials")

PREFIX_LENGTH = 5


class BreachStatus(str, enum.Enum):
    BREACHED = "breached"
    NOT_FOUND = "not_found"
    UNAVAILABLE = "unavailable"


class BreachedPasswordChecker(Protocol):
    def check(self, password: str) -> BreachStatus: ...


class NoBreachCheck:
    """Screening switched off (tests, offline development)."""

    def check(self, password: str) -> BreachStatus:
        return BreachStatus.UNAVAILABLE


def sha1_prefix_and_suffix(password: str) -> tuple[str, str]:
    digest = hashlib.sha1(password.encode("utf-8")).hexdigest().upper()
    return digest[:PREFIX_LENGTH], digest[PREFIX_LENGTH:]


# A range fetcher maps a five-character prefix to the provider's response body.
RangeFetcher = Callable[[str], str]


class RangeLookupChecker:
    """Generic k-anonymity checker over a ``RangeFetcher``.

    Response lines are ``SUFFIX:COUNT``; padding entries (count 0, as returned
    when padding is requested) are ignored.
    """

    def __init__(self, fetch_range: RangeFetcher):
        self._fetch_range = fetch_range

    def check(self, password: str) -> BreachStatus:
        try:
            prefix, suffix = sha1_prefix_and_suffix(password)
            body = self._fetch_range(prefix)
            for line in body.splitlines():
                candidate, _, count = line.strip().partition(":")
                if candidate.upper() == suffix and count.strip().isdigit() and int(count) > 0:
                    return BreachStatus.BREACHED
            return BreachStatus.NOT_FOUND
        except Exception as exc:  # fail open on any provider/network/parse problem
            logger.warning("Breached-password lookup unavailable (%s); continuing with local policy", type(exc).__name__)
            return BreachStatus.UNAVAILABLE


HIBP_RANGE_URL = "https://api.pwnedpasswords.com/range/{prefix}"
HIBP_TIMEOUT_SECONDS = 2.0


def hibp_fetch_range(prefix: str, *, timeout: float = HIBP_TIMEOUT_SECONDS) -> str:
    """Pwned Passwords range API (no credentials needed). ``Add-Padding``
    hides the true size of the answer from anyone observing the response."""
    if len(prefix) != PREFIX_LENGTH or any(ch not in "0123456789ABCDEF" for ch in prefix):
        raise ValueError("Range prefix must be five upper-case hexadecimal characters.")
    request = urllib.request.Request(HIBP_RANGE_URL.format(prefix=prefix),
                                     headers={"Add-Padding": "true", "User-Agent": "WOLVSTREET-credentials"})
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 - fixed https URL
        if response.status != 200:
            raise urllib.error.HTTPError(request.full_url, response.status, "unexpected status", response.headers, None)
        return response.read().decode("utf-8")


def hibp_checker() -> RangeLookupChecker:
    return RangeLookupChecker(hibp_fetch_range)
