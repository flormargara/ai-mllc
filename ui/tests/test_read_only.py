"""The panel never writes: only GET is accepted and the journal stays intact."""

from __future__ import annotations

import http.client
import socket
from pathlib import Path

import pytest

NON_GET_METHODS = ["POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS", "TRACE", "PROPFIND"]
PATHS = ["/", "/api/state", "/api/seq", "/api/stage/features", "/api/timeline", "/api/artifacts/features", "/api/artifact-content/intake?path=a.md", "/static/js/main.js", "/nope"]


def _snapshot(mllc_root: Path) -> dict[str, bytes]:
    """Every file under ``.mllc/`` with its exact bytes."""
    return {
        p.relative_to(mllc_root).as_posix(): p.read_bytes()
        for p in sorted(mllc_root.rglob("*"))
        if p.is_file()
    }


@pytest.mark.parametrize("method", NON_GET_METHODS)
@pytest.mark.parametrize("path", PATHS)
def test_no_method_other_than_get_is_accepted(demo_panel, method: str, path: str) -> None:
    status, headers, body = demo_panel.request(method, path, body=b"{}" if method in {"POST", "PUT", "PATCH"} else None)
    assert status == 405
    assert headers["Allow"] == "GET"
    if method == "HEAD":
        assert body == b""


def test_a_refused_head_request_sends_no_body_on_the_wire(demo_panel) -> None:
    # http.client hides a stray body after a HEAD answer, so read the raw bytes.
    with socket.create_connection((demo_panel.host, demo_panel.port), timeout=5) as sock:
        sock.sendall(b"HEAD /api/state HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n")
        raw = b""
        while chunk := sock.recv(4096):
            raw += chunk
    head, _, body = raw.partition(b"\r\n\r\n")
    assert head.startswith(b"HTTP/1.0 405") or head.startswith(b"HTTP/1.1 405")
    assert body == b""


def test_journal_is_byte_for_byte_identical_after_browsing_and_rejected_writes(
    demo_panel, demo_project: Path
) -> None:
    mllc_root = demo_project / ".mllc"
    before = _snapshot(mllc_root)
    assert before

    for path in ("/", "/api/seq", "/api/state", "/static/js/main.js", "/static/css/dashboard.css"):
        demo_panel.get(path)
    for method in NON_GET_METHODS:
        for path in PATHS:
            demo_panel.request(method, path, body=b"{}")
    demo_panel.get("/api/state")

    assert _snapshot(mllc_root) == before


def test_an_invented_http_method_is_refused_too(demo_panel) -> None:
    conn = http.client.HTTPConnection(demo_panel.host, demo_panel.port, timeout=5)
    try:
        conn.request("BREW", "/api/state")
        assert conn.getresponse().status == 405
    finally:
        conn.close()
