"""Deterministic core for MLLC.

This package is the sole authority over the canonical `.mllc/` state. It
exposes typed logical operations (initialize, inspect, record_result,
decide, migrate); nothing outside this package writes journal entries.
"""

from mllc_core.errors import ConflictError, MllcCoreError, ValidationError
from mllc_core.operations import Core

__all__ = [
    "Core",
    "MllcCoreError",
    "ConflictError",
    "ValidationError",
]
