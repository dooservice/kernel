---
name: kernel-module
description: Build a feature as a dooservice-kernel module - its layout, configuration section, ports, events, routes, errors, migrations, health checks, commands and tests. Use when adding or changing a module in a service built on the kernel.
---

# Build a module

A module is a class that declares what it adds. The kernel collects it at boot; the module
never wires itself in. Follow `AGENTS.md` for every file you write.

## 1. Lay out the package

One file per job. Create only the files the module needs:

```
<module>/
  module.py       the Module subclass: declarations only
  config.py       its configuration section
  constants.py    every constant of the module
  errors.py       its domain errors
  ports.py        the Protocols it provides to others
  events.py       the events it publishes
  domain.py       msgspec structs it works with
  models.py       Tortoise models
  repository.py   persistence only, no business rules
  service.py      the business rules
  schemas.py      request and response bodies
  router.py       the HTTP routes, as a controller class
```

## 2. Configuration

```python
class ShopConfig(msgspec.Struct, forbid_unknown_fields=True):
    section: ClassVar[str] = "shop"

    currency: str = "USD"
```

- Every field has a default that works; a missing table means defaults.
- Secrets are never defaults. They come from the environment or a file
  (`APP__SHOP__TOKEN__FILE=/run/secrets/token`).
- A new key goes into deployed files only after the version that knows it is running:
  unknown keys stop the boot.
- Read it with `config.section(ShopConfig)`.

## 3. Ports

```python
class PlanLimits(Protocol):
    def projects(self) -> int: ...


class BillingModule(Module):
    name = "billing"
    provides = (PlanLimits,)

    async def on_startup(self, app: FastAPI) -> None:
        Ports.of(app).provide(PlanLimits, StripeLimits())
```

- A consumer lists the port in `requires` and asks with `Ports.of(request.app).get(PlanLimits)`.
- Never read or write `app.state.<name>` for something another module offers.
- If two modules need each other, the one that boots first keeps `Ports.of(app)` and asks
  when it uses the port.
- `default=True` only for an implementation production really runs without the real one.

## 4. Events

```python
class OrderPlaced(msgspec.Struct, frozen=True):
    order_id: uuid.UUID
```

- Publish facts in the past tense (`OrderPlaced`, `ProjectDeleted`), never commands.
- Publish with `app.state.events.publish(event)`, or through `Events` as a port when the
  application provides it as one.
- A subscriber maps the event to a method in `subscriptions()`. It must tolerate the event
  twice and must not assume another subscriber ran.
- If losing the event would leave data wrong, write it with `Outbox` inside the transaction
  that makes the change.
- Cleanup after a deletion is done by events, with a periodic reconcile that clears what an
  event missed.

## 5. Routes and errors

- A controller class builds an `APIRouter` and exposes it; `module.py` lists it in `routers`
  (or `root_routers` for webhooks).
- Every field in a request schema uses a `dooservice_kernel.validated` type. If none fits,
  add one with the `kernel-field-type` skill. Never `pattern=`.
- A failure raises a named error from the module's `errors.py`:

  ```python
  class OrderNotFoundError(NotFoundError):
      code = "order_not_found"
      title = "Order Not Found"
  ```

- `detail` is for the log; values the client needs for its sentence go in `params`.

## 6. Database

- List the models module in `orm_model_modules`.
- Every schema change is a migration in the application's migrations package. Adding an
  indexed field needs `AddField` and `AddIndex`; `db_index=True` alone creates no index.
- Explain fields in the model's docstring, not with `#:` above them.
- Writes that span tables go in `UnitOfWork.atomic()`.

## 7. Background work, health and commands

- A timer is a `Periodic("name", self.method, every=SECONDS, first_after=SECONDS)` returned
  from `listeners()`. Put both durations in `constants.py`.
- `health_checks()` returns what `/health/ready` must ask of this module, by name.
- `commands()` returns the functions the command line mounts under the module's name.

## 8. Test

```python
async def test_orders(kernel_harness) -> None:
    async with kernel_harness([ShopModule()], sections=[ShopConfig(currency="PEN")]) as shop:
        assert (await shop.client.get("/api/orders")).status_code == 200
```

- Replace a port with `Ports.of(shop.app).replace(Kind, Fake())`. Fakes live in the tests.
- Write a test for the contract others rely on and for each bug fixed, not for every line.

## Done when

- `make lint`, `make format-check` and `make typecheck` pass.
- No `#` comments, no regular expressions, no loose functions, no `_` names, no short names.
- Every constant is in `constants.py`, every error in `errors.py`, every field typed.
