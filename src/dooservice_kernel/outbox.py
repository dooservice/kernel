"""Events that are not lost when the process stops before delivering them.

`Outbox.add(event)` writes the event in the same transaction as the change it announces,
and the outbox module's relay publishes it afterwards, so either both happen or neither
does. Delivery is at least once: a handler may see an event twice and must not mind.

The relay takes each event before publishing it, so two processes never publish the same
one at once. An event a handler refused is offered again, waiting longer each time, and
given up with an error in the log after its last attempt. Delivered events are deleted
after a week.

The application lists `OutboxModule()` among its modules and adds
`OutboxModule.table()` to one of its migrations; the table is `kernel_outbox`. A table
created before 0.6.0 needs `OutboxModule.retries()` in a new migration.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
import logging

from fastapi import FastAPI
import msgspec
from tortoise import fields
from tortoise.expressions import F, Q
from tortoise.migrations import operations as ops
from tortoise.models import Model

from .constants import (
    BATCH,
    OUTBOX_CLEANUP_EVERY_SECONDS,
    OUTBOX_KEEP_DELIVERED,
    OUTBOX_LEASE_SECONDS,
    OUTBOX_MAX_ATTEMPTS,
    OUTBOX_RETRY_CAP_SECONDS,
    RELAY_EVERY_SECONDS,
    TABLE,
)
from .events import Events
from .periodic import Periodic
from .ports import Ports
from .registry import Listener, Module

log = logging.getLogger(__name__)


class OutboxModel(Model):
    """An event waiting to be published. `attempts` counts the times a relay took it, and
    `available_at` is when one may take it again: after a refusal, or once the lease of a
    relay that stopped runs out."""

    id = fields.BigIntField(primary_key=True)
    name = fields.CharField(max_length=255)
    payload = fields.TextField()
    created_at = fields.DatetimeField(auto_now_add=True)
    delivered_at = fields.DatetimeField(null=True, db_index=True)
    attempts = fields.IntField(default=0, db_default=0)
    available_at = fields.DatetimeField(null=True)

    class Meta(Model.Meta):
        table = TABLE


class Outbox:
    def __init__(self, events: Events) -> None:
        self.events = events

    async def add(self, event: object) -> None:
        await OutboxModel.create(name=Events.name_of(type(event)), payload=msgspec.json.encode(event).decode())

    async def relay(self) -> int:
        """Publish what is waiting, oldest first. How many events this relay took."""
        now = datetime.now(UTC)
        waiting = (
            await OutboxModel.filter(self.free(now), delivered_at__isnull=True, attempts__lt=OUTBOX_MAX_ATTEMPTS)
            .order_by("id")
            .limit(BATCH)
        )
        taken = 0
        for row in waiting:
            if await self.take(row, now):
                await self.offer(row)
                taken += 1
        return taken

    async def forget(self) -> int:
        """Delete delivered events past their keeping time. Events given up stay, to be looked into."""
        return await OutboxModel.filter(delivered_at__lt=datetime.now(UTC) - OUTBOX_KEEP_DELIVERED).delete()

    @staticmethod
    def free(now: datetime) -> Q:
        return Q(available_at__isnull=True) | Q(available_at__lte=now)

    async def take(self, row: OutboxModel, now: datetime) -> bool:
        """Whether this relay got the event: one update that only matches while nobody holds
        it, so of two processes reading the same row only one takes it."""
        taken = await OutboxModel.filter(self.free(now), id=row.id, delivered_at__isnull=True).update(
            attempts=F("attempts") + 1,
            available_at=now + timedelta(seconds=OUTBOX_LEASE_SECONDS),
        )
        row.attempts += 1
        return taken == 1

    async def offer(self, row: OutboxModel) -> None:
        now = datetime.now(UTC)
        if await self.published(row):
            await OutboxModel.filter(id=row.id).update(delivered_at=now)
        elif row.attempts >= OUTBOX_MAX_ATTEMPTS:
            log.error("outbox event %s (%s) was refused %s times and is given up", row.id, row.name, row.attempts)
        else:
            wait = min(2**row.attempts, OUTBOX_RETRY_CAP_SECONDS)
            await OutboxModel.filter(id=row.id).update(available_at=now + timedelta(seconds=wait))

    async def published(self, row: OutboxModel) -> bool:
        kind = self.events.kinds.get(row.name)
        if kind is None:
            log.warning("nothing subscribes to %s: outbox event %s is dropped", row.name, row.id)
            return True
        try:
            event = msgspec.json.decode(row.payload, type=kind)
        except msgspec.DecodeError:
            log.exception("outbox event %s no longer reads as %s", row.id, row.name)
            return False
        return await self.events.publish(event)


class OutboxModule(Module):
    name = "outbox"
    orm_model_modules = ("dooservice_kernel.outbox",)
    provides = (Outbox,)

    async def on_startup(self, app: FastAPI) -> None:
        Ports.of(app).provide(Outbox, Outbox(app.state.events))

    def listeners(self, app: FastAPI) -> Sequence[Listener]:
        outbox = Ports.of(app).get(Outbox)
        return (
            Periodic("outbox relay", outbox.relay, every=RELAY_EVERY_SECONDS),
            Periodic("outbox cleanup", outbox.forget, every=OUTBOX_CLEANUP_EVERY_SECONDS),
        )

    @staticmethod
    def table() -> ops.CreateModel:
        """The migration operation that creates `kernel_outbox`, for the application's own."""
        return ops.CreateModel(
            name="OutboxModel",
            fields=[
                ("id", fields.BigIntField(primary_key=True)),
                ("name", fields.CharField(max_length=255)),
                ("payload", fields.TextField()),
                ("created_at", fields.DatetimeField(auto_now_add=True)),
                ("delivered_at", fields.DatetimeField(null=True, db_index=True)),
                ("attempts", fields.IntField(default=0, db_default=0)),
                ("available_at", fields.DatetimeField(null=True)),
            ],
            options={"table": TABLE, "app": "models", "pk_attr": "id"},
        )

    @staticmethod
    def retries() -> list[ops.AddField]:
        """The operations that bring a `kernel_outbox` created before 0.6.0 up to date."""
        return [
            ops.AddField(model_name="OutboxModel", name="attempts", field=fields.IntField(default=0, db_default=0)),
            ops.AddField(model_name="OutboxModel", name="available_at", field=fields.DatetimeField(null=True)),
        ]
