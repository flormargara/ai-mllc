"""Finding the outputs a stage left under its artifact directory.

When a result is recorded, every file under the stage's artifact directory
that the caller did not reference is registered on its behalf, so nothing a
stage produced goes unrecorded even when the skill that wrote it does not
know MLLC. This module only finds those files; ``operations`` decides what
to record.

Left out of the scan:

- ``scratch/`` directly under the stage directory — the stage's working
  area, never an output;
- hidden files and directories (a name starting with ``.``), such as editor
  or notebook checkpoints.

The exclusion rule lives here, in ``stage_files``, so every consumer that
lists a stage's files applies the same one. A relative artifact location is
resolved against the project root (the directory holding the ``.mllc/``
state root). Symbolic links to directories are not followed.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Iterable, Iterator

SCRATCH_DIRNAME = "scratch"


def _absolute(project_root: Path, location: str) -> str:
    """``location`` as a normalized absolute path, for comparison only."""
    return os.path.normpath(os.path.join(str(project_root), location))


def stage_files(stage_base: Path) -> Iterator[Path]:
    """The files under ``stage_base`` that can be outputs of the stage, in a
    stable order: depth-first, directories and names sorted.

    Leaves out ``scratch/`` directly under ``stage_base`` and every hidden
    file or directory. Entries are not checked for being regular files.
    """
    for dirpath, dirnames, filenames in os.walk(stage_base, followlinks=False):
        current = Path(dirpath)
        dirnames[:] = sorted(
            d
            for d in dirnames
            if not d.startswith(".")
            and not (current == stage_base and d == SCRATCH_DIRNAME)
        )
        for name in sorted(filenames):
            if not name.startswith("."):
                yield current / name


def unreferenced_outputs(
    project_root: Path, stage_dir: str, referenced: Iterable[str]
) -> list[str]:
    """Locations of the files under ``stage_dir`` that ``referenced`` does
    not name, in a stable order, written as ``<stage_dir>/<relative path>``.
    """
    base = Path(_absolute(project_root, stage_dir))
    if not base.is_dir():
        return []
    named = {_absolute(project_root, loc) for loc in referenced}
    prefix = stage_dir.rstrip("/")
    found: list[str] = []
    for path in stage_files(base):
        if not path.is_file() or os.path.normpath(str(path)) in named:
            continue
        found.append(f"{prefix}/{path.relative_to(base).as_posix()}")
    return found
