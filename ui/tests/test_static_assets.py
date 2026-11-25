"""The page is a thin HTML file plus one small script per concern."""

from __future__ import annotations

import http.client
import re

import pytest


def test_the_root_serves_the_page(demo_panel) -> None:
    status, headers, body = demo_panel.get("/")
    assert status == 200
    assert headers["Content-Type"].startswith("text/html")
    assert '<html lang="es">' in body.decode("utf-8")


def test_every_script_and_style_the_page_names_is_served(demo_panel) -> None:
    _, _, body = demo_panel.get("/")
    html = body.decode("utf-8")
    assets = ["/" + a for a in re.findall(r'(?:src|href)="(static/[^"]+)"', html)]
    assert any(a.endswith(".js") for a in assets) and any(a.endswith(".css") for a in assets)
    for asset in assets:
        status, headers, content = demo_panel.get(asset)
        assert status == 200, asset
        assert content
        expected = "text/css" if asset.endswith(".css") else "text/javascript"
        assert headers["Content-Type"].startswith(expected), asset


def test_every_module_imported_by_a_script_is_served(demo_panel) -> None:
    seen: set[str] = set()
    pending = ["/static/js/main.js"]
    while pending:
        asset = pending.pop()
        if asset in seen:
            continue
        seen.add(asset)
        status, _, content = demo_panel.get(asset)
        assert status == 200, asset
        base = asset.rsplit("/", 1)[0]
        for spec in re.findall(r'from\s+"(\.{1,2}/[^"]+)"', content.decode("utf-8")):
            parts = base.split("/")
            for piece in spec.split("/"):
                if piece == "..":
                    parts.pop()
                elif piece != ".":
                    parts.append(piece)
            pending.append("/".join(parts))
    assert len(seen) >= 5


def test_the_page_is_in_spanish_and_has_no_remote_resources(demo_panel) -> None:
    html = demo_panel.get("/")[2].decode("utf-8")
    assert "Panel de seguimiento" in html
    assert "http://" not in html and "https://" not in html


@pytest.mark.parametrize(
    "path",
    [
        "/static/../server.py",
        "/static/%2e%2e/server.py",
        "/static/js/../../server.py",
        "/static//etc/passwd",
        "/static/js/",
        "/static/js",
        "/static/nope.js",
        "/static/js/main.py",
        "/nope",
    ],
)
def test_nothing_outside_the_static_files_is_served(demo_panel, path: str) -> None:
    status, _, body = demo_panel.get(path)
    assert status == 404
    assert b"import" not in body


def test_responses_carry_hardening_headers(demo_panel) -> None:
    for path in ("/", "/api/state", "/static/js/main.js"):
        _, headers, _ = demo_panel.get(path)
        assert headers["X-Content-Type-Options"] == "nosniff"
        assert "default-src 'self'" in headers["Content-Security-Policy"]


def test_a_query_string_does_not_change_the_route(demo_panel) -> None:
    conn = http.client.HTTPConnection(demo_panel.host, demo_panel.port, timeout=5)
    try:
        conn.request("GET", "/api/state?x=1")
        assert conn.getresponse().status == 200
    finally:
        conn.close()
