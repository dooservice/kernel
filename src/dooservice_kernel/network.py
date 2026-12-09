"""The address a request came from, as the edge in front of the service reports it.

`X-Forwarded-For` is client-written, so the address comes from the one header the edge sets
itself (`[network] client_address_header`, e.g. `cf-connecting-ip`), or the socket when none
is configured. The edge must be the only way in, or the header is the caller's to write.
"""

from __future__ import annotations

import ipaddress
from typing import ClassVar

from fastapi import Request
import msgspec

from .config import Config
from .constants import MAX_ADDRESS_LENGTH
from .ports import Ports


class NetworkConfig(msgspec.Struct, forbid_unknown_fields=True):
    """An empty header means the socket's peer, right when nothing sits in front."""

    section: ClassVar[str] = "network"

    client_address_header: str = ""


class ClientAddress:
    @staticmethod
    def of(request: Request) -> str:
        peer = request.client.host if request.client else ""
        header = Ports.of(request.app).get(Config).section(NetworkConfig).client_address_header.strip().lower()
        if not header:
            return peer
        return ClientAddress.normalized(request.headers.get(header, "")) or peer

    @staticmethod
    def normalized(value: str) -> str:
        """An IP address or nothing, so a throttle key is never an arbitrary caller string."""
        try:
            return str(ipaddress.ip_address(value.strip()[:MAX_ADDRESS_LENGTH]))
        except ValueError:
            return ""
