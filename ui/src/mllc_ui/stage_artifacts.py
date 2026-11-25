"""The artifacts of one stage, as the artifacts endpoint lists and serves them.

The listing carries metadata only (see ``artifact_discovery`` for how the
artifacts are found). Bytes are served by ``find_servable`` + the server, and
only for files this listing would show, of a type in
``artifact_types.SERVABLE_TYPES``.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mllc_core.errors import NotFoundError
from mllc_core.operations import Core

from mllc_ui import artifact_types
from mllc_ui.artifact_discovery import Artifact, collect
from mllc_ui.live_fingerprint import fingerprint


@dataclass(frozen=True)
class ServableFile:
    path: Path
    content_type: str


def _discover(mllc_root: Path | str, stage: str) -> tuple[str, list[Artifact], bool] | None:
    """``(fingerprint, artifacts, truncated)``, or ``None`` when there is no initiative."""
    root = Path(mllc_root)
    token = fingerprint(root)  # before reading: a racing write only causes a refetch
    try:
        view = Core(root).inspect()
    except NotFoundError:
        return None
    artifacts, truncated = collect(root, view, stage)
    return token, artifacts, truncated


def build_artifacts(mllc_root: Path | str, stage: str) -> dict[str, Any]:
    """The payload of the artifacts endpoint for one of the seven stages."""
    discovered = _discover(mllc_root, stage)
    if discovered is None:
        return {"status": "empty", "fingerprint": fingerprint(mllc_root)}
    token, artifacts, truncated = discovered
    return {
        "status": "ok",
        "fingerprint": token,
        "stage": stage,
        "truncated": truncated,
        "artifacts": [a.to_dict(stage) for a in artifacts],
    }


def find_servable(mllc_root: Path | str, stage: str, path: str) -> ServableFile | None:
    """The file behind ``path`` when the stage lists it and its type may be served."""
    discovered = _discover(mllc_root, stage)
    if discovered is None:
        return None
    for artifact in discovered[1]:
        if artifact.path == path and artifact.servable and artifact.resolved is not None:
            content_type = artifact_types.content_type_for(artifact.name)
            if content_type is not None:
                return ServableFile(artifact.resolved, content_type)
    return None
