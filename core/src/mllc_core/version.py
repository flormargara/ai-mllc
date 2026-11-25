"""The version ``mllc-core --version`` reports.

Run from a checkout (an editable install), the package metadata stays frozen
at the last install while the code follows ``git checkout``; the checkout's
own ``pyproject.toml`` is then the truth. Anywhere else, the installed
metadata is.
"""

from __future__ import annotations

import re
from importlib.metadata import version as _installed_version
from pathlib import Path

DISTRIBUTION = "mllc-core"

# core/src/mllc_core/version.py -> core/pyproject.toml
_CHECKOUT_PYPROJECT = Path(__file__).resolve().parents[2] / "pyproject.toml"

_PROJECT_TABLE = re.compile(r"^\[project\][ \t]*$", re.MULTILINE)
_NEXT_TABLE = re.compile(r"^\[", re.MULTILINE)


def _project_field(table: str, field: str) -> str | None:
    match = re.search(rf'^{field}[ \t]*=[ \t]*"([^"\n]*)"', table, re.MULTILINE)
    return match.group(1) if match else None


def _checkout_version(pyproject: Path) -> str | None:
    """The ``[project]`` version of the core's own pyproject, if it is there."""
    try:
        text = pyproject.read_text(encoding="utf-8")
    except OSError:
        return None
    table = _PROJECT_TABLE.search(text)
    if table is None:
        return None
    following = _NEXT_TABLE.search(text, table.end())
    body = text[table.end() : following.start() if following else len(text)]
    if _project_field(body, "name") != DISTRIBUTION:
        return None
    return _project_field(body, "version")


def current_version() -> str:
    return _checkout_version(_CHECKOUT_PYPROJECT) or _installed_version(DISTRIBUTION)
