"""Structured errors raised by the deterministic core.

Every error carries a machine-readable ``code`` and enough structured
``details`` for a caller to react programmatically. Raising one of these
never leaves the journal mutated: operations validate before they write.
"""

from __future__ import annotations

from typing import Any


class MllcCoreError(Exception):
    """Base class for all structured core errors."""

    code = "core_error"

    def __init__(self, message: str, **details: Any) -> None:
        super().__init__(message)
        self.message = message
        self.details = details

    def to_dict(self) -> dict[str, Any]:
        return {"error": self.code, "message": self.message, "details": self.details}


class ConflictError(MllcCoreError):
    """A write declared a stale expected sequence, or violates single-writer.

    Raised for both the expected-sequence conflict and any structural
    "wrong turn" transition (e.g. ``decide`` before ``record_result``).
    Neither mutates the journal.
    """

    code = "conflict"


class ValidationError(MllcCoreError):
    """A request's structural header or arguments are invalid."""

    code = "validation_error"


class NotFoundError(MllcCoreError):
    """A referenced initiative or result does not exist."""

    code = "not_found"


class IncompatibleSchemaError(MllcCoreError):
    """The journal's schema version is incompatible with this core version."""

    code = "incompatible_schema"
