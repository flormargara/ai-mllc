"""Where a stage artifact may live: inside the project root, nowhere else.

References to artifacts are written by an agent, so a reference is untrusted
text. ``resolve_inside`` is the only way the panel turns such a text into a
file system path, and it refuses everything that could reach outside the
project root: parent segments (``..``), backslashes (a reference uses ``/``
only), absolute paths (POSIX and drive-letter forms), home shortcuts, and
symbolic links whose target is outside the root. The project root is the
directory that holds ``.mllc/``.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

_DRIVE_LETTER = re.compile(r"[A-Za-z]:")

# Directory, under the project root, where stages leave their artifacts (one subdirectory per stage).
ARTIFACTS_DIR = "mllc-artifacts"


class UnsafePath(ValueError):
    """The reference is not a path the panel is willing to resolve."""


def project_root_of(mllc_root: Path | str) -> Path:
    """The project root for an ``.mllc/`` root: its parent directory, resolved."""
    return Path(mllc_root).absolute().parent.resolve()


def _check_text(raw: Any) -> list[str]:
    """Validate the textual shape of a reference; return its meaningful segments."""
    if not isinstance(raw, str) or not raw.strip():
        raise UnsafePath("a reference must be a non-empty text")
    if "\x00" in raw:
        raise UnsafePath("a reference cannot contain a NUL character")
    if "\\" in raw:
        raise UnsafePath("backslashes are not allowed")
    if raw[0] == "/" or _DRIVE_LETTER.match(raw):
        raise UnsafePath("absolute paths are not allowed")
    segments = raw.split("/")
    if ".." in segments:
        raise UnsafePath("parent segments are not allowed")
    if segments[0].startswith("~"):
        raise UnsafePath("home shortcuts are not allowed")
    meaningful = [s for s in segments if s not in ("", ".")]
    if not meaningful:
        raise UnsafePath("a reference must name a file")
    return meaningful


def resolve_inside(project_root: Path | str, raw: Any) -> Path:
    """Resolve ``raw`` against ``project_root``, or raise ``UnsafePath``.

    The result is the fully resolved path (symbolic links followed). It need
    not exist: a reference to a missing file is still a safe reference.
    """
    _check_text(raw)
    root = Path(project_root).resolve()
    try:
        resolved = (root / raw).resolve()
    except (OSError, RuntimeError, ValueError) as exc:  # loops, over-long names
        raise UnsafePath("the path cannot be resolved") from exc
    if resolved == root or root not in resolved.parents:
        raise UnsafePath("the path leaves the project root")
    return resolved
