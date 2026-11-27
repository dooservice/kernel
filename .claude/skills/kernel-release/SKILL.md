---
name: kernel-release
description: Change dooservice-kernel itself and release a version - deciding whether a change belongs in the kernel, keeping it generic, writing the changelog, versioning, make bump, and moving the services that depend on it. Use for any change under src/dooservice_kernel or a release.
---

# Change and release the kernel

## 1. Does it belong here?

Put it in the kernel only if **more than one service** would need it and it names no product.
Otherwise it is a module in the service that needs it. When unsure, it is a module.

## 2. Keep it generic

- No import of anything but the standard library and the dependencies in `pyproject.toml`;
  `tests/test_stands_alone.py` enforces it.
- No product name, domain, cookie name, prefix or table of an application: those come in
  through `Profile`, configuration or a port.
- An optional dependency goes behind an extra (`postgres`, `redis`, `metrics`, `tracing`,
  `testing`) and is imported only by the file that needs it.

## 3. Judge what it breaks

A change to `Module`, `Config`, `Profile`, `ApplicationBuilder`, `Ports`, `Events`, an error
category or a `validated` type changes every service on the kernel.

- Breaking change: bump the **minor** version while the kernel is 0.x (0.5.1 → 0.6.0).
- Compatible addition: minor version.
- Fix with no change in behaviour anyone relies on: patch version (0.5.1 → 0.5.2).

## 4. Commit

- Small commits, one change each, `git commit -s`, no `Co-Authored-By`.
- Messages: `feat: …`, `fix: …`, `perf: …`, `docs: …`, in one line saying what it does.
- Run `make lint`, `make format-check` and `make typecheck`. `make bump` runs the whole
  suite; do not wait for it locally.

## 5. Changelog

Add the section **before** releasing; `make bump` refuses without it.

```markdown
## [0.6.0] — 2026-11-27

### Changed
- `Module.commands()` returns … instead of …. Move a service by …

### Added
- …

### Fixed
- `LanguageTag` accepts … : … was refused.
```

- One line per change, in English, saying what a user of the kernel notices.
- For a breaking change, say what to change in a service.
- Commit it as `docs: changelog for 0.6.0`.

## 6. Release

```sh
make bump VERSION=0.6.0
```

It runs `make check`, sets the version, locks, commits `chore: bump kernel to 0.6.0`, tags
and pushes. A tag that was pushed is consumed: if CI fails after it, fix and release the
next patch version; never move a tag.

## 7. Move the services

In each service that uses the kernel:

```toml
[tool.uv.sources]
dooservice-kernel = { git = "https://github.com/dooservice/kernel", tag = "0.6.0" }
```

Then `uv lock`, apply what the changelog says to change, run that service's checks and
release it the way that service releases.
