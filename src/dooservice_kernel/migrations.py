from __future__ import annotations

from importlib import import_module
import logging
from pkgutil import iter_modules

import msgspec
from tortoise import Tortoise, connections
from tortoise.migrations.api.migrate import migrate
from tortoise.migrations.recorder import MigrationRecorder

from .catalog import TableCatalog
from .constants import APP_LABEL, INITIAL_MIGRATION, MIGRATIONS_TABLE
from .db import DatabaseEngine

log = logging.getLogger(__name__)


class Baseline(msgspec.Struct, frozen=True):
    """A database that predates migrations: when `sentinel_table` is there and the
    migrations table is not, `migration` is stamped as applied without running it."""

    migration: str
    sentinel_table: str


class Squash(msgspec.Struct, frozen=True):
    """The application's chain was squashed: its old migrations were replaced by a new
    `0001_initial` that builds the schema the last of them, `through`, left.

    A database that recorded `through` has that schema already. Its old migrations are
    forgotten and the first migration of every chain is recorded without running, so no
    table is touched; later migrations then run as usual.
    """

    through: str


class SquashGapError(RuntimeError):
    def __init__(self, through: str) -> None:
        super().__init__(
            f"this database stopped before migration {through}: run the release that still has the old"
            " migrations first, so it reaches the schema the squashed ones start from"
        )


class MigrationChains:
    """The migrations on disk of every app the engine configures, by app label."""

    def __init__(self, engine: DatabaseEngine) -> None:
        self.engine = engine

    def names(self) -> dict[str, set[str]]:
        found: dict[str, set[str]] = {}
        for label, app in self.engine.tortoise_config()["apps"].items():
            package = app.get("migrations")
            if package:
                found[label] = {module.name for module in iter_modules(import_module(package).__path__)}
        return found


class MigrationRunner:
    """Applies native Tortoise migrations. A database the `baseline` describes is
    stamped first, and one the `squash` describes is moved to the squashed chains, both
    without executing any SQL, so existing data is never touched."""

    def __init__(self, engine: DatabaseEngine, baseline: Baseline | None = None, squash: Squash | None = None) -> None:
        self.engine = engine
        self.baseline = baseline
        self.squash = squash

    async def table_exists(self, table_name: str) -> bool:
        return await TableCatalog(connections.get("default")).has(table_name)

    async def needs_baseline(self) -> bool:
        if self.baseline is None:
            return False
        await Tortoise.init(config=self.engine.tortoise_config())
        try:
            has_migrations = await self.table_exists(MIGRATIONS_TABLE)
            has_data = await self.table_exists(self.baseline.sentinel_table)
        finally:
            await connections.close_all()
        return not has_migrations and has_data

    async def stamp_baseline(self) -> None:
        assert self.baseline is not None
        log.info("pre-migration database detected: stamping %s without executing SQL", self.baseline.migration)
        await self.run_migrate(target=f"{APP_LABEL}.{self.baseline.migration}", fake=True)

    async def squashed_away(self) -> list[str]:
        """The application's migrations this database recorded that are no longer on disk."""
        if self.squash is None:
            return []
        on_disk = MigrationChains(self.engine).names().get(APP_LABEL, set())
        await Tortoise.init(config=self.engine.tortoise_config())
        try:
            if not await self.table_exists(MIGRATIONS_TABLE):
                return []
            recorded = await MigrationRecorder(connections.get("default")).applied_migrations()
        finally:
            await connections.close_all()
        return sorted(key.name for key in recorded if key.app_label == APP_LABEL and key.name not in on_disk)

    async def adopt_squash(self, old: list[str]) -> None:
        assert self.squash is not None
        if self.squash.through not in old:
            raise SquashGapError(self.squash.through)
        log.info("squashed migrations: forgetting %d old ones and recording each chain's first", len(old))
        await Tortoise.init(config=self.engine.tortoise_config())
        try:
            recorder = MigrationRecorder(connections.get("default"))
            for name in old:
                await recorder.record_unapplied(APP_LABEL, name)
        finally:
            await connections.close_all()
        for label, names in MigrationChains(self.engine).names().items():
            if INITIAL_MIGRATION in names:
                await self.run_migrate(target=f"{label}.{INITIAL_MIGRATION}", fake=True)

    async def upgrade(self) -> None:
        await self.run_migrate()

    async def run_migrate(self, target: str | None = None, fake: bool = False) -> None:
        await Tortoise.init(config=self.engine.tortoise_config())
        try:
            await migrate(config=self.engine.tortoise_config(), target=target, fake=fake)
        finally:
            await connections.close_all()

    async def ensure_schema(self) -> None:
        if await self.needs_baseline():
            await self.stamp_baseline()
        elif old := await self.squashed_away():
            await self.adopt_squash(old)
        await self.upgrade()
