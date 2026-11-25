"""The token the page polls to know whether anything it shows has changed.

The journal only changes when a result or a decision is recorded, but the
artifacts of a stage change on their own (an agent appending to an experiment
log, for example). The token therefore combines:

- the last journal sequence, and
- for every artifact the page would list for any of the seven stages
  (referenced by a result, or found under ``mllc-artifacts/<stage>/``), its
  path, state, size and modification time.

Only file metadata is read, never file contents. A file that is missing,
vanishes while being looked at or cannot be read counts as "not there": it
changes the token when it appears or disappears and never raises.

Reading the references needs the journal replayed; that result is kept per
``.mllc/`` root until the last sequence moves, so a poll with nothing new only
lists directories and stats files.
"""

from __future__ import annotations

import hashlib
import os
import threading
from dataclasses import dataclass
from pathlib import Path

from mllc_core.errors import NotFoundError
from mllc_core.operations import Core, InspectView
from mllc_core.schema import STAGES

from mllc_ui import artifact_discovery

_NOT_INITIATED = "sin-iniciativa"
_UNREADABLE = "ilegible"


@dataclass(frozen=True)
class Snapshot:
    last_seq: int
    token: str


_views: dict[Path, tuple[int, InspectView]] = {}
_lock = threading.Lock()


def _view(root: Path, last_seq: int) -> InspectView:
    """``Core.inspect()`` for the root, reused while the last sequence is the same."""
    with _lock:
        cached = _views.get(root)
        if cached is not None and cached[0] == last_seq:
            return cached[1]
    view = Core(root).inspect()  # outside the lock: it reads the whole journal
    with _lock:
        _views[root] = (last_seq, view)
    return view


def _file_facts(path: Path | None) -> str:
    if path is None:
        return "-"
    try:
        info = os.stat(path)
    except OSError:
        return "-"
    return f"{info.st_size}:{info.st_mtime_ns}"


def _artifact_facts(root: Path, last_seq: int) -> list[str]:
    try:
        view = _view(root, last_seq)
    except NotFoundError:
        return [_NOT_INITIATED]
    except Exception:  # an unreadable journal is reported by the state endpoint
        return [_UNREADABLE]
    facts: list[str] = []
    for stage in STAGES:
        try:
            artifacts, truncated = artifact_discovery.collect(root, view, stage)
        except OSError:
            facts.append(f"{stage}|{_UNREADABLE}")
            continue
        facts.append(f"{stage}|{'+' if truncated else ''}")
        for artifact in artifacts:
            facts.append(f"{stage}|{artifact.path}|{artifact.state}|{_file_facts(artifact.resolved)}")
    return facts


def snapshot(mllc_root: Path | str) -> Snapshot:
    """The last journal sequence and the token for the ``.mllc/`` root."""
    root = Path(mllc_root).absolute()
    last_seq = Core(root).journal.last_seq()  # before the rest: a racing write only causes a refetch
    digest = hashlib.blake2b("\n".join(_artifact_facts(root, last_seq)).encode("utf-8"), digest_size=6)
    return Snapshot(last_seq=last_seq, token=f"{last_seq}-{digest.hexdigest()}")


def fingerprint(mllc_root: Path | str) -> str:
    """A short token that changes whenever the page has something new to show.

    It is the token of ``snapshot``: the last journal sequence together with
    the state of the artifacts the page lists. Every payload that carries a
    ``fingerprint`` reports this token.
    """
    return snapshot(mllc_root).token
