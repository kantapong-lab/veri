"""Detect private IP literals and CIDRs using explicit address ranges."""
from __future__ import annotations

import re
from ipaddress import ip_network

from .types import Detection, DetectionType

_PRIVATE_IPV4 = tuple(ip_network(net) for net in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
_PRIVATE_IPV6 = (
    ip_network("fc00::/7"),
    *(ip_network(f"::ffff:{net.network_address}/{96 + net.prefixlen}") for net in _PRIVATE_IPV4),
)

# The expressions find candidates. ip_network validates octets, compression and prefixes.
_ADDRESS = re.compile(
    r"(?<![\w.:])(?:[0-9a-f]{0,4}:){2,8}"
    r"(?:[0-9]{1,3}(?:\.[0-9]{1,3}){3}|[0-9a-f]{0,4})(?![\w:]|\.[\w.])"
    r"|(?<![\w.])(?:[0-9]{1,3}\.){3}[0-9]{1,3}(?!\w|\.[\w.])",
    re.IGNORECASE,
)
_PREFIX = re.compile(r"/[0-9]+(?![\w/%]|\.[\w.])")


class PrivateIPDetector:
    type = DetectionType.PRIVATE_IP

    def scan(self, text: str) -> list[Detection]:
        found = []
        for address in _ADDRESS.finditer(text):
            end = address.end()
            # A numeric path immediately after a URL's host is still a URL path.
            if text[max(0, address.start() - 2):address.start()] != "//":
                if prefix := _PREFIX.match(text, end):
                    if prefix.end() - end > 4:
                        continue
                    end = prefix.end()
            try:
                network = ip_network(text[address.start():end], strict=False)
            except ValueError:
                continue
            ranges = _PRIVATE_IPV4 if network.version == 4 else _PRIVATE_IPV6
            if any(network.subnet_of(private) for private in ranges):
                found.append(Detection(self.type, address.start(), end, 1.0))
        return found
