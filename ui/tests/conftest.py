"""Shared fixtures: a real panel server bound to a free port, driven over HTTP."""

from __future__ import annotations

import http.client
import json
import threading
from pathlib import Path
from typing import Iterator

import pytest

from mllc_ui.demo import build_demo_project
from mllc_ui.server import make_server


class Panel:
    """A running panel server plus a tiny HTTP client for it."""

    def __init__(self, server) -> None:
        self.server = server
        self.host, self.port = server.server_address[:2]

    def request(self, method: str, path: str, body: bytes | None = None):
        conn = http.client.HTTPConnection(self.host, self.port, timeout=5)
        try:
            conn.request(method, path, body=body)
            response = conn.getresponse()
            return response.status, dict(response.getheaders()), response.read()
        finally:
            conn.close()

    def get(self, path: str):
        return self.request("GET", path)

    def get_json(self, path: str) -> dict:
        status, _, body = self.get(path)
        assert status == 200, (path, status, body)
        return json.loads(body)


def _serve(mllc_root: Path) -> Iterator[Panel]:
    server = make_server(mllc_root, "127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield Panel(server)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@pytest.fixture
def demo_project(tmp_path: Path) -> Path:
    return build_demo_project(tmp_path / "demo")


@pytest.fixture
def demo_panel(demo_project: Path) -> Iterator[Panel]:
    yield from _serve(demo_project / ".mllc")


@pytest.fixture
def empty_panel(tmp_path: Path) -> Iterator[Panel]:
    yield from _serve(tmp_path / "vacio" / ".mllc")


def ref(location: str, description: str = "Archivo de prueba", skill: str = "frame-initiative") -> dict:
    """An artifact reference in the shape an agent declares it."""
    return {"location": location, "description": description, "skill": skill}


def as_ref(raw) -> dict:
    """A test's short spelling of a reference — a path, or ``{"path", "label"}`` —
    as a declared reference."""
    if isinstance(raw, str):
        return ref(raw)
    return ref(raw["path"], raw.get("label") or "Archivo de prueba")


def write_legacy_intake(mllc_root: Path, refs) -> str:
    """A journal written with the previous schema: an initiative and one accepted
    intake result whose references are stored verbatim, in the old free form."""
    journal = Path(mllc_root) / "journal"
    journal.mkdir(parents=True, exist_ok=True)
    result_id = "result_legacy00001"
    entries = [
        ("initiative_created", {"initiative_id": "initiative_legacy0001"}),
        (
            "result_recorded",
            {
                "header": {
                    "result_id": result_id,
                    "initiative_id": "initiative_legacy0001",
                    "stage": "intake",
                    "schema_version": 1,
                    "depends_on": [],
                    "artifact_refs": list(refs),
                    "rule_evaluations": [],
                },
                "content": {"conclusion": "Alcance acordado."},
            },
        ),
        ("decision_recorded", {"result_id": result_id, "decision": "aceptar", "decided_by": "ds", "rationale": None}),
    ]
    for seq, (kind, payload) in enumerate(entries, start=1):
        entry = {
            "seq": seq,
            "kind": kind,
            "recorded_at": "2026-01-01T00:00:00+00:00",
            "schema_version": 1,
            "payload": payload,
        }
        (journal / f"{seq:06d}-{kind}.json").write_text(json.dumps(entry), encoding="utf-8")
    return result_id
