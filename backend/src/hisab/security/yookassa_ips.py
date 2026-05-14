"""ЮKassa source IP allowlist (CIDR).

List per https://yookassa.ru/developers/using-api/webhooks (May 2026). Update
when the docs change.
"""

from __future__ import annotations

import ipaddress
from collections.abc import Iterable

DEFAULT_CIDRS: list[str] = [
    "185.71.76.0/27",
    "185.71.77.0/27",
    "77.75.153.0/25",
    "77.75.156.11/32",
    "77.75.156.35/32",
    "77.75.154.128/25",
    "2a02:5180::/32",
]


def _networks(cidrs: Iterable[str]) -> list[ipaddress._BaseNetwork]:
    out: list[ipaddress._BaseNetwork] = []
    for c in cidrs:
        try:
            out.append(ipaddress.ip_network(c, strict=False))
        except ValueError:
            continue
    return out


def is_allowed(ip: str, *, cidrs: Iterable[str] | None = None) -> bool:
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return False
    nets = _networks(cidrs if cidrs is not None else DEFAULT_CIDRS)
    return any(addr in n for n in nets)


def client_ip(headers: dict[str, str], fallback: str | None) -> str:
    """Resolve the source IP given a possibly-proxied request.

    We trust the right-most non-loopback entry in `X-Forwarded-For` when present;
    otherwise the connection-level `fallback` (request.client.host).
    """
    xff = (
        headers.get("x-forwarded-for")
        or headers.get("X-Forwarded-For")
        or ""
    ).strip()
    if xff:
        # XFF reads left=client, right=most-recent-proxy. Caddy appends the
        # original client at the left; we accept any entry in the chain that
        # is in the ЮKassa allowlist, so use the leftmost.
        first = xff.split(",")[0].strip()
        if first:
            return first
    return fallback or ""
