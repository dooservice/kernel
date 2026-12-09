"""The schemas besides the application's own: a module whose tables live apart.

A package that ships modules of its own keeps their tables in a Tortoise app of their own,
with a migration chain of their own, so installing it adds its tables and leaving it out
leaves none behind. Modules that name no schema share the application's.
"""

from __future__ import annotations

import msgspec


class Schema(msgspec.Struct, frozen=True):
    """The Tortoise app a module's tables belong to, and the package of its migrations."""

    app: str
    migrations: str


class SchemaApp(msgspec.Struct, frozen=True):
    """One Tortoise app as the engine configures it: its label, its models and its migrations."""

    label: str
    models: tuple[str, ...]
    migrations: str

    def tortoise_entry(self) -> dict:
        return {"models": list(self.models), "default_connection": "default", "migrations": self.migrations}
