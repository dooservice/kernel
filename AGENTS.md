# AGENTS.md

Rules for anyone, person or AI, who writes code in this repository or in a service built on
it. They are short on purpose: each one is a rule, not a suggestion.

## What this repository is

`dooservice-kernel`: an async base for modular FastAPI services. The kernel knows nothing
about any feature. Features are **modules**; the application describes itself in a
**profile**; what it cannot run without is a **boundary**. Read `README.md` before a change.

## Commands

```sh
make install        # uv sync --all-extras
make lint           # ruff check
make format         # ruff format
make typecheck      # basedpyright
make check          # everything CI runs: lint, format-check, typecheck, pytest
make bump VERSION=x # release; see the kernel-release skill
```

Before handing over a change, run `make lint`, `make format-check` and `make typecheck`.
Run only the tests of what you touched; CI and `make bump` run the whole suite.

## Skills

| Skill | Use it to |
|---|---|
| `.claude/skills/kernel-module` | Build a module on the kernel: config, ports, events, routes, errors, tests |
| `.claude/skills/kernel-field-type` | Add a request field type to `validated.py` with its rule and code |
| `.claude/skills/kernel-release` | Change the kernel itself and release a version |

## Language

- Code, identifiers, docstrings, tests, commit messages and these files: **English**.
- Text a person reads in a product is never written by the server: a `DomainError` carries a
  `code` and `params`, and the client writes the sentence in the reader's language.
- No country, company or product named in the kernel. `tests/test_stands_alone.py` fails if
  the kernel imports anything but the standard library and its own dependencies.

## Python rules

### Structure

- Behaviour lives in **small classes**, one job per class, one class per idea. No
  module-level functions with behaviour; the only one allowed is a pytest fixture.
- A new behaviour gets its own small class in its own file; never a stray function appended
  at the end of an existing module.
- Prefer `@staticmethod` on a class when there is no state; never a loose helper.
- `match`/`case` to dispatch over a union or a closed set of tags, not a long `if`/`elif`.
- All I/O is `async`. Nothing blocks the event loop.

### Names

- Every name says what it is: `pending_renewals`, not `items`, `data`, `res`, `tmp`.
- No names of one to three letters (`v`, `g`, `up`, `by`, `e`), loop variables included.
  `for module in modules`, never `for m in modules`.
- No leading underscores: no `_name`, `_method`, `__private`. A name that should not be used
  from outside lives in a class nobody imports.
- Classes are nouns (`BootOrder`, `SecretCipher`); methods read as what they answer or do
  (`ready()`, `section()`, `provide()`).

### Comments and docstrings

- No `#` comments between lines of code: no explanations, no section separators, no notes.
- Allowed: docstrings, and tool directives (`# noqa`, `# type:`, `# pyright:`).
- Docstrings are short: one or two sentences saying **why** the thing exists or what it
  guarantees, not what the next line does. Longer reasoning goes in the commit body or the
  changelog.
- A Tortoise field is explained in its model's docstring, never with `#:` above the field:
  the comment ends up in the generated SQL and breaks schema comparisons.

### Imports

- All imports at the top of the file. Never inside a function, method or class.
- `from __future__ import annotations` first in every module, after the module docstring.
- Relative imports inside the package (`from .ports import Ports`).

### Constants

- One `constants.py` per package, with every constant of that package. Never in routers or
  next to the code that uses them.
- Each constant that is not obvious carries a `#:` line saying why it has that value.
- Durations end in `_SECONDS` (or are `timedelta`); sizes say their unit (`_BYTES`).
- A closed set of values is a `StrEnum` or `frozenset`, never a tuple of loose strings.
- No constant that is used once and says nothing its value does not already say.

### Validation

- No regular expressions. No `re`, no `*_PATTERN`, no `pattern=` in fields.
- Validate with what the libraries already provide (`email-validator`, Pydantic `HttpUrl`,
  `zoneinfo`, `uuid.UUID`), else a short string-method rule in `field_rules.Rules`.
- Every request field uses a type from `dooservice_kernel.validated`; each refuses with its
  own code (`invalid_email`, `invalid_domain`).
- Validate only at real boundaries: requests, configuration, what another system sends. No
  defensive checks for what cannot happen inside the code.
- Do not re-implement a rule another system already enforces (git branch names, DNS limits a
  provider checks).

### Data

- Domain values are `msgspec.Struct` (`frozen=True` for events). Request and response bodies
  are Pydantic models. ORM models are Tortoise and never leave their repository.
- Configuration sections are `msgspec.Struct` with `forbid_unknown_fields=True` and a
  `section: ClassVar[str]`.
- Identifiers are `uuid.UUID` in the code and one spelling (`str(uuid)`) in storage.

### Errors

- Domain failures raise a named subclass of a kernel category (`NotFoundError`,
  `ConflictError`…) with its own `code` and `title`. Never a bare `Exception` or `ValueError`.
- Each package keeps its errors in its `errors.py`.
- `detail` is for whoever reads the log, in English; `params` carries what the client needs
  to write its sentence. Never put a sentence for a person in `detail`.
- Errors never register their own handler: the kernel answers every `DomainError` as RFC 9457.
- Catch only what you can handle, and re-raise with `from` to keep the cause.

### Wiring

- A module never wires itself in and the kernel never imports a module.
- What one module offers another is a **port**: declared in `provides`/`requires`,
  registered with `Ports.of(app).provide(Kind, implementation)` in `on_startup`, and asked
  for with `Ports.of(request.app).get(Kind)`. Never a name on `app.state`.
- A module that needs a port from one that boots after it keeps the `Ports` and asks at the
  moment of use; it does not add a cycle to `requires`.
- A module tells others something happened with an **event**; the publisher never knows who
  listens. Events that must not be lost go through the `Outbox`, in the same transaction.
- No `Null*` implementations kept around for tests. A test stands a fake in with
  `Ports.of(app).replace(Kind, Fake())`.

### Tests

- Few and meaningful: a test for a bug you fix, or for a contract other code relies on.
- Use `kernel_harness` instead of building an application by hand.
- Tests follow every rule above, names and language included.

## Changes and commits

- One logical change per commit, small enough to read on its own. Split a large change with
  `git add` by groups into ordered commits.
- Commit messages in one line, saying what the change does:
  `fix: a section with no table in the file comes with its defaults`.
- Every commit is signed off (`git commit -s`). No `Co-Authored-By` lines.
- A change to `Module`, `Config`, `Profile` or `ApplicationBuilder` changes every service on
  the kernel: say in the changelog what it breaks and how to move.
- Nothing goes into the kernel that only one application needs. It belongs in that
  application, as a module.
