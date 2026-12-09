"""The kernel's own constants. A module's live in that module."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from string import ascii_letters, ascii_lowercase, digits

REQUEST_ID_HEADER = "X-Request-Id"
OAUTH_STATE_TTL_SECONDS = 600
OTP_DIGITS = 6
#: The most of a password bcrypt reads; it refuses a longer one.
BCRYPT_MAX_BYTES = 72

QUESTIONS = {
    "sqlite": "SELECT name FROM sqlite_master WHERE type = 'table' AND name = ?",
    "postgres": (
        "SELECT table_name FROM information_schema.tables WHERE table_schema = current_schema() AND table_name = $1"
    ),
    "mysql": ("SELECT table_name FROM information_schema.tables WHERE table_schema = DATABASE() AND table_name = %s"),
}

DEFAULT_CONFIG_PATH = Path("data/config.toml")
CONFIG_ENV_VAR = "APP_CONFIG"
KERNEL_SECTIONS = frozenset({"server", "database", "session", "cors", "modules"})

APP_LABEL = "models"
#: The pragmas a SQLite connection runs with when its URL names none of its own.
SQLITE_PRAGMAS = {"synchronous": "NORMAL", "busy_timeout": "5000"}

ENTRY_POINTS = "dooservice_kernel.modules"

LABEL_CHARACTERS = frozenset(ascii_lowercase + digits + "-")
CODE_CHARACTERS = frozenset(ascii_letters + digits + "-_.")
HEX_CHARACTERS = frozenset(digits + "abcdef")

LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s [%(request_id)s] %(message)s"

MIGRATIONS_TABLE = "tortoise_migrations"
#: The first migration of every chain, the one a squash records without running.
INITIAL_MIGRATION = "0001_initial"

TABLE = "kernel_outbox"
RELAY_EVERY_SECONDS = 1.0
BATCH = 100
#: Times the relay offers an event before it gives up on it and logs it as lost.
OUTBOX_MAX_ATTEMPTS = 10
#: How long a relay owns the events it took: another process takes them only after, if it stopped.
OUTBOX_LEASE_SECONDS = 300
#: The longest wait between two offers of an event its handlers refused; the wait doubles up to it.
OUTBOX_RETRY_CAP_SECONDS = 3600
#: How long a delivered event stays in the table, to look into what happened.
OUTBOX_KEEP_DELIVERED = timedelta(days=7)
OUTBOX_CLEANUP_EVERY_SECONDS = 3600

SEPARATOR = "__"
FROM_FILE = "file"

PROBLEM_CONTENT_TYPE = "application/problem+json"

CHANNEL = "dooservice_kernel.events"

PREFIX = "dooservice_kernel:throttle:"

#: Two years, subdomains included.
HSTS_VALUE = "max-age=63072000; includeSubDomains"
#: An API answers JSON and redirects; nothing it returns runs scripts or is framed.
API_CONTENT_SECURITY_POLICY = "default-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
#: Nothing an API returns uses a device.
PERMISSIONS_POLICY = "accelerometer=(), camera=(), geolocation=(), gyroscope=(), microphone=(), usb=()"
#: Links out of an API answer carry no URL, which may hold an id or a token.
REFERRER_POLICY = "no-referrer"
#: Closed outside debug.
DOCUMENTATION_PATHS = frozenset({"/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"})
#: The only methods whose Origin is checked.
UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
#: Well above any form or webhook an API takes.
MAX_BODY_BYTES = 2_000_000
#: The code of an unsafe request refused for its Origin.
ORIGIN_NOT_ALLOWED = "origin_not_allowed"
#: The code of a request refused for a body over `MAX_BODY_BYTES`.
BODY_TOO_LARGE = "body_too_large"
#: IPv6 with an IPv4 tail included.
MAX_ADDRESS_LENGTH = 45
