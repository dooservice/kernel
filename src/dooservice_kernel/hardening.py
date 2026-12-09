"""HTTP hardening an API installs as an extension of the app the kernel builds.

Unsafe requests with a foreign Origin are refused: a site on the same registrable domain
gets the SameSite=lax session cookie sent with a form it posts, but it cannot forge the
Origin. Agents, webhooks and command-line clients send no Origin.
"""

from __future__ import annotations

from collections.abc import Sequence
from urllib.parse import urlsplit

from fastapi import FastAPI
from starlette.datastructures import MutableHeaders
from starlette.responses import JSONResponse, PlainTextResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .config import Config
from .constants import (
    API_CONTENT_SECURITY_POLICY,
    BODY_TOO_LARGE,
    DOCUMENTATION_PATHS,
    HSTS_VALUE,
    MAX_BODY_BYTES,
    ORIGIN_NOT_ALLOWED,
    PERMISSIONS_POLICY,
    REFERRER_POLICY,
    UNSAFE_METHODS,
)
from .health import Boundary


class Refusal:
    @staticmethod
    def of(status: int, code: str, title: str, detail: str) -> JSONResponse:
        return JSONResponse(
            {"type": "about:blank", "title": title, "status": status, "code": code, "detail": detail},
            status_code=status,
            media_type="application/problem+json",
        )


class OriginGuard:
    def __init__(self, app: ASGIApp, allowed: frozenset[str]) -> None:
        self.app = app
        self.allowed = allowed

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["method"] in UNSAFE_METHODS:
            origin = self.origin_of(scope)
            if origin is not None and origin not in self.allowed:
                refused = Refusal.of(
                    403, ORIGIN_NOT_ALLOWED, "Origin Not Allowed", "requests from this page are not accepted"
                )
                await refused(scope, receive, send)
                return
        await self.app(scope, receive, send)

    @staticmethod
    def origin_of(scope: Scope) -> str | None:
        for name, value in scope["headers"]:
            if name == b"origin":
                return value.decode("latin-1").rstrip("/")
        return None


class BodyLimit:
    def __init__(self, app: ASGIApp, limit: int = MAX_BODY_BYTES) -> None:
        self.app = app
        self.limit = limit

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        for name, value in scope["headers"]:
            if name == b"content-length" and value.isdigit() and int(value) > self.limit:
                await self.too_large()(scope, receive, send)
                return
        received = 0

        async def counted() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.limit:
                    raise BodyTooLargeError()
            return message

        try:
            await self.app(scope, counted, send)
        except BodyTooLargeError:
            await self.too_large()(scope, receive, send)

    def too_large(self) -> JSONResponse:
        return Refusal.of(413, BODY_TOO_LARGE, "Body Too Large", f"requests are limited to {self.limit} bytes")


class BodyTooLargeError(Exception):
    pass


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers.setdefault("Strict-Transport-Security", HSTS_VALUE)
                headers.setdefault("X-Content-Type-Options", "nosniff")
                headers.setdefault("Referrer-Policy", REFERRER_POLICY)
                headers.setdefault("Permissions-Policy", PERMISSIONS_POLICY)
                headers.setdefault("Content-Security-Policy", API_CONTENT_SECURITY_POLICY)
            await send(message)

        await self.app(scope, receive, send_with_headers)


class DocumentationGate:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["path"] in DOCUMENTATION_PATHS:
            await PlainTextResponse("Not Found", status_code=404)(scope, receive, send)
            return
        await self.app(scope, receive, send)


class WebHardening:
    def __init__(self, config: Config) -> None:
        self.config = config

    def allowed_origins(self) -> frozenset[str]:
        public = urlsplit(self.config.server.public_url)
        own = f"{public.scheme}://{public.netloc}"
        return frozenset({*(origin.rstrip("/") for origin in self.config.cors.origins), own})

    def install(self, app: FastAPI, boundaries: Sequence[Boundary]) -> None:
        if not self.config.server.debug:
            app.add_middleware(DocumentationGate)
        app.add_middleware(SecurityHeadersMiddleware)
        app.add_middleware(OriginGuard, allowed=self.allowed_origins())
        app.add_middleware(BodyLimit)
