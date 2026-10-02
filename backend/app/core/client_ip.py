"""The client IP address for login abuse control (architecture D-41).

Forwarding headers are believed only as far as configured trusted proxies
(``TRUSTED_PROXIES``) vouch for them, never blindly:

    socket peer not a trusted proxy  -> the peer is the client; X-Forwarded-For
                                        is ignored (anyone can send it)
    socket peer a trusted proxy      -> walk X-Forwarded-For from the right,
                                        skipping trusted proxies; the first
                                        other address is the client

Each proxy appends the address it received the request from, so entries to
the left of the first untrusted one were written by the client itself and
prove nothing. A malformed entry ends the walk at the proxy that recorded it.

Run the ASGI server so that it does not rewrite the peer itself from
forwarding headers for untrusted senders (uvicorn: ``--forwarded-allow-ips``
limited to the real proxy, or ``--no-proxy-headers``); see the Phase 03B
deployment prerequisites.
"""
from ipaddress import IPv4Address, IPv4Network, IPv6Address, IPv6Network, ip_address
from typing import Iterable, Optional, Union

from starlette.requests import Request


Address = Union[IPv4Address, IPv6Address]
Network = Union[IPv4Network, IPv6Network]

UNKNOWN_CLIENT = "unknown"


def _parse(value: Optional[str]) -> Optional[Address]:
    if not value:
        return None
    try:
        address = ip_address(value.strip())
    except ValueError:
        return None
    if isinstance(address, IPv6Address) and address.ipv4_mapped is not None:
        return address.ipv4_mapped
    return address


def _trusted(address: Address, proxies: Iterable[Network]) -> bool:
    return any(address.version == network.version and address in network for network in proxies)


def resolve_client_ip(peer: Optional[str], forwarded_for: list[str], proxies: list[Network]) -> str:
    """The client address for a request from ``peer`` carrying the given
    X-Forwarded-For header values. Pure; see the module docstring."""
    current = _parse(peer)
    if current is None:
        return UNKNOWN_CLIENT
    hops = [hop.strip() for value in forwarded_for for hop in value.split(",")]
    while _trusted(current, proxies) and hops:
        previous = _parse(hops.pop())
        if previous is None:
            break
        current = previous
    return str(current)


def client_ip(request: Request, proxies: list[Network]) -> str:
    return resolve_client_ip(request.client.host if request.client else None,
                             request.headers.getlist("x-forwarded-for"), proxies)


def throttle_subject(address: str) -> str:
    """The unit a client is throttled as: its IPv4 address, or its IPv6 /64
    (one subscriber typically holds a whole /64 and can rotate within it)."""
    parsed = _parse(address)
    if isinstance(parsed, IPv6Address):
        return str(IPv6Network((parsed, 64), strict=False))
    return str(parsed) if parsed is not None else UNKNOWN_CLIENT
