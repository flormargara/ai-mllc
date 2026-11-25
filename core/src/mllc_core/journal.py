"""Append-only journal storage under ``.mllc/journal/``.

Each entry is one immutable file, numbered by sequence, written by
rename-based atomic replace. An entry is never reopened or edited: a
correction is always a new, later entry. Non-versionable bookkeeping
(the single-writer lock) is segregated under ``.mllc/run/`` and is not
meant to be committed to git.

This module has no knowledge of initiatives, results, or decisions; it
only knows how to append, read, and enumerate numbered JSON entries. The
domain semantics live in ``operations.py``.
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator

from mllc_core.errors import ConflictError

JOURNAL_DIRNAME = "journal"
RUN_DIRNAME = "run"
ENTRY_GLOB = "*.json"
_SEQ_WIDTH = 6


@dataclass(frozen=True)
class JournalEntry:
    seq: int
    kind: str
    recorded_at: str
    schema_version: int
    payload: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "seq": self.seq,
            "kind": self.kind,
            "recorded_at": self.recorded_at,
            "schema_version": self.schema_version,
            "payload": self.payload,
        }

    @staticmethod
    def from_dict(data: dict[str, Any]) -> "JournalEntry":
        return JournalEntry(
            seq=data["seq"],
            kind=data["kind"],
            recorded_at=data["recorded_at"],
            schema_version=data["schema_version"],
            payload=data["payload"],
        )


def _entry_filename(seq: int, kind: str) -> str:
    return f"{seq:0{_SEQ_WIDTH}d}-{kind}.json"


class Journal:
    """Append-only, single-writer numbered-file journal.

    ``root`` is the ``.mllc/`` directory. The journal never mutates or
    deletes an existing entry file; ``append`` either creates exactly one
    new file or raises ``ConflictError`` without touching the directory.
    """

    def __init__(self, root: Path) -> None:
        self.root = root
        self.journal_dir = root / JOURNAL_DIRNAME
        self.run_dir = root / RUN_DIRNAME

    def ensure_dirs(self) -> None:
        self.journal_dir.mkdir(parents=True, exist_ok=True)
        self.run_dir.mkdir(parents=True, exist_ok=True)
        gitignore = self.run_dir / ".gitignore"
        if not gitignore.exists():
            gitignore.write_text("*\n", encoding="utf-8")

    def _entry_paths(self) -> list[Path]:
        if not self.journal_dir.exists():
            return []
        # In-flight writes live in dot-prefixed temp files until their atomic
        # rename; readers must never see them.
        return sorted(
            p for p in self.journal_dir.glob(ENTRY_GLOB) if not p.name.startswith(".")
        )

    def last_seq(self) -> int:
        paths = self._entry_paths()
        if not paths:
            return 0
        last = paths[-1].name
        seq_str = last.split("-", 1)[0]
        return int(seq_str)

    def read_all(self) -> list[JournalEntry]:
        entries = []
        for path in self._entry_paths():
            with path.open("r", encoding="utf-8") as fh:
                entries.append(JournalEntry.from_dict(json.load(fh)))
        return entries

    def iter_all(self) -> Iterator[JournalEntry]:
        for path in self._entry_paths():
            with path.open("r", encoding="utf-8") as fh:
                yield JournalEntry.from_dict(json.load(fh))

    def append(self, *, expected_last_seq: int, entry: JournalEntry) -> JournalEntry:
        """Append ``entry`` if ``expected_last_seq`` matches the journal's
        actual last sequence. Otherwise raise ``ConflictError`` without
        writing anything. The write itself is atomic: build the file in a
        temp path in the same directory, then ``os.rename`` into place.
        """
        self.ensure_dirs()
        actual_last_seq = self.last_seq()
        if expected_last_seq != actual_last_seq:
            raise ConflictError(
                "expected_last_seq does not match the journal's actual last "
                "sequence; the write was rejected and the journal was not "
                "modified",
                expected_last_seq=expected_last_seq,
                actual_last_seq=actual_last_seq,
            )

        seq = actual_last_seq + 1
        stamped = JournalEntry(
            seq=seq,
            kind=entry.kind,
            recorded_at=entry.recorded_at,
            schema_version=entry.schema_version,
            payload=entry.payload,
        )
        final_path = self.journal_dir / _entry_filename(seq, entry.kind)

        fd, tmp_path = tempfile.mkstemp(
            dir=str(self.journal_dir), prefix=f".tmp-{seq:0{_SEQ_WIDTH}d}-", suffix=".json"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(stamped.to_dict(), fh, indent=2, sort_keys=True)
                fh.write("\n")
                fh.flush()
                os.fsync(fh.fileno())
            os.rename(tmp_path, final_path)
        except Exception:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
            raise

        return stamped
