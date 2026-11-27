---
name: kernel-field-type
description: Add or change a request field type in dooservice_kernel.validated, with its rule in field_rules.Rules and its own error code, without regular expressions. Use when a request needs a kind of value no existing validated type covers.
---

# Add a request field type

A field type is the rule for one kind of value, written once and used by every request that
takes one. A bad value is answered 422 with the field and its own code.

## 1. Check it does not exist

Read `src/dooservice_kernel/validated.py`. Reuse a type when one fits, even under another
name (`InstanceName = DnsLabel`). Add a type only for a value with a rule of its own.

## 2. Pick the cheapest rule

In this order, stop at the first that is enough:

1. **Constraints**: `Trimmed` or `Lowered`, `Field(min_length=, max_length=, ge=, le=)`.
2. **A library**: Pydantic (`HttpUrl`, `UrlConstraints`), `email-validator`, `zoneinfo`,
   `uuid`, `ipaddress`.
3. **A string rule**: a `@staticmethod` on `Rules` in `field_rules.py`, built from string
   methods and character sets kept in `constants.py`.

Never `re`, never `pattern=`. Do not copy a rule that the system receiving the value already
enforces.

## 3. Write the rule

```python
@staticmethod
def sha256(value: str) -> str:
    if len(value) != 64 or not set(value) <= HEX_CHARACTERS:
        raise PydanticCustomError("invalid_sha256", "not a SHA-256 digest")
    return value
```

- The error code is `invalid_<what>`, lower case, and stable: clients translate it.
- The message is a short English phrase for the log.
- Return the value normalised (trimmed, lowered, one spelling) so storage sees one form.
- A docstring only when the reason for the rule is not obvious.

## 4. Declare the type

```python
Sha256 = Annotated[str, Trimmed, Field(max_length=64), AfterValidator(Rules.sha256)]
```

- Always a `max_length`, even when the rule implies one: it bounds the work before the rule runs.
- An optional variant accepts the empty string explicitly (`Rules.identifier_or_empty`),
  never `None` by accident.

## 5. Cover it and record it

- Add accepted and refused examples to `tests/test_validated.py`, including a real value the
  type must accept.
- Measure a real value before setting a limit on a field another program sends; a token or a
  JWT is often longer than expected.
- Add an `### Added` (or `### Fixed`) line to the next `CHANGELOG.md` version.
- Tell whoever owns the client that a new code exists, so it gets its translated text.
