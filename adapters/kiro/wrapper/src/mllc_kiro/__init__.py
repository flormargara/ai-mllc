"""Thin Kiro adapter over the MLLC deterministic core."""

from mllc_kiro.adapter import (
    OPERATIONS,
    STATUS_ERROR,
    STATUS_OK,
    STATUS_RECOVERABLE,
    run,
)

__all__ = [
    "OPERATIONS",
    "STATUS_ERROR",
    "STATUS_OK",
    "STATUS_RECOVERABLE",
    "run",
]
