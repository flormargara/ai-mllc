"""The journal as a timeline: every raw entry, oldest first, read-only.

The entries come straight from the core's journal reader. Nothing here derives
selection, validity or the current path; the only interpretation is which stage
an entry belongs to: a result names it in its header, and a decision or a rule
evaluation takes the stage of the result it refers to.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from mllc_core.journal import Journal, JournalEntry
from mllc_core.schema import (
    ENTRY_DECISION_RECORDED,
    ENTRY_INITIATIVE_CREATED,
    ENTRY_RESULT_RECORDED,
    ENTRY_RULE_EVALUATION_RECORDED,
)

from mllc_ui.live_fingerprint import fingerprint


def _result_fields(entry: JournalEntry) -> dict[str, Any]:
    header = entry.payload["header"]
    return {
        "stage": header["stage"],
        "result_id": header["result_id"],
        "conclusion": entry.payload.get("content", {}).get("conclusion"),
    }


def _decision_fields(entry: JournalEntry, stages: dict[str, str]) -> dict[str, Any]:
    payload = entry.payload
    return {
        "stage": stages.get(payload["result_id"]),
        "result_id": payload["result_id"],
        "decision": payload["decision"],
        "decided_by": payload.get("decided_by"),
        "rationale": payload.get("rationale") or None,
    }


def _evaluation_fields(entry: JournalEntry, stages: dict[str, str]) -> dict[str, Any]:
    payload = entry.payload
    return {
        "stage": stages.get(payload["result_id"]),
        "result_id": payload["result_id"],
        "rule_id": payload["rule_id"],
        "rule_version": payload["rule_version"],
        "outcome": payload["outcome"],
        "effective_force": payload["effective_force"],
    }


def _entry_view(entry: JournalEntry, stages: dict[str, str]) -> dict[str, Any]:
    view: dict[str, Any] = {
        "seq": entry.seq,
        "kind": entry.kind,
        "recorded_at": entry.recorded_at,
        "stage": None,
    }
    if entry.kind == ENTRY_INITIATIVE_CREATED:
        view["initiative_id"] = entry.payload.get("initiative_id")
    elif entry.kind == ENTRY_RESULT_RECORDED:
        view.update(_result_fields(entry))
    elif entry.kind == ENTRY_DECISION_RECORDED:
        view.update(_decision_fields(entry, stages))
    elif entry.kind == ENTRY_RULE_EVALUATION_RECORDED:
        view.update(_evaluation_fields(entry, stages))
    return view


def build_timeline(mllc_root: Path | str) -> dict[str, Any]:
    """The payload of the timeline endpoint for the ``.mllc/`` root.

    Entries are in journal order (oldest first). An unreadable journal
    propagates to the server, which reports it without a traceback.
    """
    root = Path(mllc_root)
    token = fingerprint(root)  # before reading: a racing write only causes a refetch
    entries = Journal(root).read_all()
    stages = {
        e.payload["header"]["result_id"]: e.payload["header"]["stage"]
        for e in entries
        if e.kind == ENTRY_RESULT_RECORDED
    }
    return {
        "status": "ok",
        "fingerprint": token,
        "entries": [_entry_view(e, stages) for e in entries],
    }
