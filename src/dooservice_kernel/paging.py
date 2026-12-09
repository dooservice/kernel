"""Where the next page of a newest-first list starts, handed to the client as an opaque text.

The moment alone would skip rows that share it, so the key of the last row shown breaks the
tie: the next page holds what is older, or as old with a smaller key.
"""

from __future__ import annotations

import base64
import binascii
from datetime import datetime

import msgspec

from .errors import BadRequestError


class UnreadableCursorError(BadRequestError):
    """A cursor this service did not hand out, or one another version wrote."""

    title = "Unreadable Cursor"

    def __init__(self, cursor: str) -> None:
        super().__init__(f"{cursor!r} is not a page cursor this list handed out")


class PageCursor(msgspec.Struct, frozen=True):
    moment: datetime
    key: str

    def encoded(self) -> str:
        return base64.urlsafe_b64encode(msgspec.json.encode(self)).decode()

    @classmethod
    def decoded(cls, cursor: str) -> PageCursor:
        try:
            return msgspec.json.decode(base64.urlsafe_b64decode(cursor.encode()), type=cls)
        except (binascii.Error, ValueError, msgspec.DecodeError) as unreadable:
            raise UnreadableCursorError(cursor) from unreadable

    @classmethod
    def after(cls, cursor: str | None) -> PageCursor | None:
        return cls.decoded(cursor) if cursor else None

    def precedes(self, moment: datetime, key: str) -> bool:
        """Whether a row at `moment` with `key` belongs after this cursor, newest first."""
        return moment < self.moment or (moment == self.moment and key < self.key)
