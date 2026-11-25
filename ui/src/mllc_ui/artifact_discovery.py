"""Finding the artifacts of one stage: what its results reference, then what is on disk.

Discovery, in order:

1. the ``artifact_refs`` of the stage's results, current result first. A
   reference is an object with a ``location`` and, when recorded, a
   ``description``, the ``skill`` that produced it and ``auto`` (the core
   registered it because the agent left it unreferenced); any other form is
   ignored. References from an older journal arrive already in this shape.
2. the files found recursively under ``<project root>/mllc-artifacts/<stage>/``
   that no reference names, marked ``unreferenced``. The scan leaves out what
   the core never registers as an output of a stage (``scratch/`` directly
   under the stage directory, hidden files and directories); a file there
   that a reference names is still listed, as referenced.

Every path, referenced or scanned, goes through ``resolve_inside``: a
reference that leaves the project root is listed as ``rejected`` and nothing
about the file it points at is read; a scanned file that leaves the root
(a symbolic link) is left out. Discovery reads metadata only.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Iterable, Iterator
from urllib.parse import quote

from mllc_core.artifacts import stage_files
from mllc_core.operations import InspectView, ResultView
from mllc_core.schema import SELECTION_VIGENTE

from mllc_ui import artifact_types
from mllc_ui.artifact_paths import ARTIFACTS_DIR, UnsafePath, project_root_of, resolve_inside

MAX_SCANNED = 500

ORIGIN_REFERENCED = "referenced"
ORIGIN_UNREFERENCED = "unreferenced"
STATE_FOUND = "found"
STATE_MISSING = "missing"
STATE_REJECTED = "rejected"


@dataclass(frozen=True)
class Artifact:
    path: str
    label: str | None
    origin: str
    state: str
    resolved: Path | None = None
    result_id: str | None = None
    selection: str | None = None
    skill: str | None = None
    auto: bool = False

    @property
    def name(self) -> str:
        return PurePosixPath(self.path).name

    @property
    def extension(self) -> str:
        return artifact_types.extension_of(self.name)

    @property
    def servable(self) -> bool:
        return self.state == STATE_FOUND and artifact_types.is_servable(self.name)

    def to_dict(self, stage: str) -> dict[str, Any]:
        size = modified_at = None
        if self.state == STATE_FOUND and self.resolved is not None:
            try:
                info = self.resolved.stat()
                size = info.st_size
                modified_at = datetime.fromtimestamp(info.st_mtime, timezone.utc).isoformat()
            except OSError:  # vanished since discovery: report it as it is now
                size = modified_at = None
        return {
            "path": self.path,
            "name": self.name,
            "label": self.label,
            "description": self.label,
            "skill": self.skill,
            "auto": self.auto,
            "extension": self.extension,
            "origin": self.origin,
            "state": self.state,
            "result_id": self.result_id,
            "selection": self.selection,
            "servable": self.servable,
            "content_url": (
                f"api/artifact-content/{stage}?path={quote(self.path, safe='')}" if self.servable else None
            ),
            "size": size,
            "modified_at": modified_at,
        }


def _text_or_none(value: Any) -> str | None:
    return value.strip() if isinstance(value, str) and value.strip() else None


def _parse_ref(ref: Any) -> tuple[str, str | None, str | None, bool] | None:
    """The ``(location, description, skill, auto)`` of a well-formed reference;
    ``None`` for anything else."""
    if not isinstance(ref, dict) or not isinstance(ref.get("location"), str):
        return None
    location = ref["location"]
    if not location.strip():
        return None
    return location, _text_or_none(ref.get("description")), _text_or_none(ref.get("skill")), ref.get("auto") is True


def _referenced(root: Path, results: Iterable[ResultView], seen: set[Any]) -> Iterator[Artifact]:
    for result in results:
        for ref in result.artifact_refs:
            parsed = _parse_ref(ref)
            if parsed is None:
                continue
            raw, label, skill, auto = parsed
            identity = {
                "result_id": result.result_id, "selection": result.selection, "skill": skill, "auto": auto,
            }
            try:
                resolved = resolve_inside(root, raw)
            except UnsafePath:
                if raw not in seen:
                    seen.add(raw)
                    yield Artifact(raw, label, ORIGIN_REFERENCED, STATE_REJECTED, **identity)
                continue
            if resolved in seen:
                continue
            seen.add(resolved)
            shown = PurePosixPath(raw).as_posix()
            found = resolved.is_file()
            yield Artifact(
                shown, label, ORIGIN_REFERENCED, STATE_FOUND if found else STATE_MISSING,
                resolved=resolved if found else None, **identity,
            )


def _candidates(root: Path, stage: str) -> Iterator[str]:
    """Project-relative paths of the files under the stage's artifacts directory."""
    base = root / ARTIFACTS_DIR / stage
    if not base.is_dir():
        return
    for path in stage_files(base):
        yield path.relative_to(root).as_posix()


def _scanned(root: Path, stage: str, seen: set[Any]) -> tuple[list[Artifact], bool]:
    found: list[Artifact] = []
    for rel in _candidates(root, stage):
        try:
            resolved = resolve_inside(root, rel)
        except UnsafePath:
            continue  # a link that leaves the root is not one of the stage's artifacts
        if resolved in seen or not resolved.is_file():
            continue
        if len(found) >= MAX_SCANNED:
            return found, True
        seen.add(resolved)
        found.append(Artifact(rel, None, ORIGIN_UNREFERENCED, STATE_FOUND, resolved=resolved))
    return found, False


def collect(mllc_root: Path | str, view: InspectView, stage: str) -> tuple[list[Artifact], bool]:
    """``(artifacts, truncated)`` of one stage, for an ``inspect()`` view already in hand."""
    project = project_root_of(Path(mllc_root))
    results = sorted(
        view.results_by_stage.get(stage, ()), key=lambda r: r.selection != SELECTION_VIGENTE
    )
    seen: set[Any] = set()
    artifacts = list(_referenced(project, results, seen))
    scanned, truncated = _scanned(project, stage, seen)
    return artifacts + scanned, truncated
