"""The throttles key on the address the edge reports, never on one the caller wrote."""

from __future__ import annotations

from types import SimpleNamespace

from starlette.requests import Request

from dooservice_kernel.config import Config
from dooservice_kernel.network import ClientAddress, NetworkConfig
from dooservice_kernel.ports import Ports
from dooservice_kernel.sections import SessionConfig


class Asked:
    @staticmethod
    def request(headers: dict[str, str], header: str) -> Request:
        config = Config(session=SessionConfig(secret="x"), sections=[NetworkConfig(client_address_header=header)])
        ports = Ports()
        ports.provide(Config, config)
        scope = {
            "type": "http",
            "headers": [(name.encode(), value.encode()) for name, value in headers.items()],
            "client": ("10.0.0.2", 5000),
            "app": SimpleNamespace(state=SimpleNamespace(ports=ports)),
        }
        return Request(scope)


def test_the_edge_header_names_the_caller_and_forwarded_for_does_not() -> None:
    asked = Asked.request({"cf-connecting-ip": "203.0.113.7", "x-forwarded-for": "198.51.100.1"}, "cf-connecting-ip")

    assert ClientAddress.of(asked) == "203.0.113.7"


def test_a_header_that_is_not_an_address_falls_back_to_the_socket() -> None:
    assert ClientAddress.of(Asked.request({"cf-connecting-ip": "anything"}, "cf-connecting-ip")) == "10.0.0.2"


def test_without_a_configured_header_the_socket_is_the_caller() -> None:
    assert ClientAddress.of(Asked.request({"x-forwarded-for": "198.51.100.1"}, "")) == "10.0.0.2"
