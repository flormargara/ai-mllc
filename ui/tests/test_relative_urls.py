"""The panel must work behind a path-prefix proxy, so no URL may be root-absolute.

A proxy that serves the panel at ``.../proxy/8765/`` strips the prefix before
forwarding. A page that asks for ``/static/...`` or ``/api/...`` would go to the
proxy's own root instead of the panel, so every address must be relative to the
document.
"""

from __future__ import annotations

import http.client
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Iterator

import pytest

STATIC = Path(__file__).resolve().parent.parent / "src" / "mllc_ui" / "static"
SHIPPED_JS = sorted(p for p in STATIC.joinpath("js").rglob("*.js"))
ROOT_ABSOLUTE = re.compile(r"""["'`]/(?:static|api)/""")
ROOT_ABSOLUTE_ATTRIBUTE = re.compile(r"""\b(?:src|href|action|data|poster)\s*=\s*["']/""", re.IGNORECASE)
ROOT_ABSOLUTE_CSS_URL = re.compile(r"""url\(\s*["']?/""")
ROOT_ABSOLUTE_IMPORT = re.compile(r"""(?:from|import)\s*\(?\s*["']/""")


def test_the_scripts_to_check_are_found() -> None:
    assert len(SHIPPED_JS) >= 10


def test_the_page_names_no_root_absolute_address() -> None:
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert not ROOT_ABSOLUTE_ATTRIBUTE.findall(html)
    assert not ROOT_ABSOLUTE.findall(html)


@pytest.mark.parametrize("script", SHIPPED_JS, ids=lambda p: p.relative_to(STATIC).as_posix())
def test_no_script_fetches_or_loads_a_root_absolute_address(script: Path) -> None:
    source = script.read_text(encoding="utf-8")
    assert not ROOT_ABSOLUTE.findall(source)
    assert not ROOT_ABSOLUTE_IMPORT.findall(source)
    assert not ROOT_ABSOLUTE_ATTRIBUTE.findall(source)


@pytest.mark.parametrize("sheet", sorted(STATIC.joinpath("css").glob("*.css")), ids=lambda p: p.name)
def test_no_style_sheet_names_a_root_absolute_address(sheet: Path) -> None:
    assert not ROOT_ABSOLUTE_CSS_URL.findall(sheet.read_text(encoding="utf-8"))


def test_artifact_content_addresses_are_relative(demo_panel) -> None:
    artifacts = demo_panel.get_json("/api/artifacts/features")["artifacts"]
    urls = [a["content_url"] for a in artifacts if a["content_url"]]
    assert urls
    assert all(url.startswith("api/artifact-content/") for url in urls)


# -- behind a prefix proxy -------------------------------------------------

PREFIX = "/user/someone/proxy/8765"


class _StrippingProxy(ThreadingHTTPServer):
    """A tiny reverse proxy that serves ``PREFIX`` + path from a panel at ``path``."""

    daemon_threads = True

    def __init__(self, upstream: tuple[str, int]) -> None:
        super().__init__(("127.0.0.1", 0), _ProxyHandler)
        self.upstream = upstream
        self.outside_prefix: list[str] = []


class _ProxyHandler(BaseHTTPRequestHandler):
    server: _StrippingProxy

    def log_message(self, *args) -> None:  # keep the test output quiet
        pass

    def do_GET(self) -> None:
        if not self.path.startswith(PREFIX + "/"):
            self.server.outside_prefix.append(self.path)  # a root-absolute request lands here
            self.send_error(404)
            return
        upstream = http.client.HTTPConnection(*self.server.upstream, timeout=5)
        try:
            upstream.request("GET", self.path[len(PREFIX):])
            response = upstream.getresponse()
            body = response.read()
            self.send_response(response.status)
            for name, value in response.getheaders():
                if name.lower() not in ("server", "date", "connection", "transfer-encoding"):
                    self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body)
        finally:
            upstream.close()


@pytest.fixture
def behind_proxy(demo_panel) -> Iterator[_StrippingProxy]:
    # The upstream Host header is the panel's own address, as a real proxy sends it.
    proxy = _StrippingProxy((demo_panel.host, demo_panel.port))
    thread = threading.Thread(target=proxy.serve_forever, daemon=True)
    thread.start()
    try:
        yield proxy
    finally:
        proxy.shutdown()
        proxy.server_close()
        thread.join(timeout=5)


def _get(proxy: _StrippingProxy, path: str) -> tuple[int, dict[str, str], bytes]:
    conn = http.client.HTTPConnection(*proxy.server_address[:2], timeout=5)
    try:
        conn.request("GET", path)
        response = conn.getresponse()
        return response.status, dict(response.getheaders()), response.read()
    finally:
        conn.close()


def _resolve(base: str, relative: str) -> str:
    """Resolve a document-relative address against the document path, as a browser does."""
    assert not relative.startswith("/"), relative
    parts = base.rsplit("/", 1)[0].split("/")
    for piece in relative.split("?")[0].split("/"):
        if piece == "..":
            parts.pop()
        elif piece != ".":
            parts.append(piece)
    query = "?" + relative.split("?", 1)[1] if "?" in relative else ""
    return "/".join(parts) + query


def test_the_page_loads_its_assets_through_a_prefix_proxy(behind_proxy) -> None:
    page = f"{PREFIX}/"
    status, _, body = _get(behind_proxy, page)
    assert status == 200
    html = body.decode("utf-8")
    assets = re.findall(r'(?:src|href)="([^"]+)"', html)
    assert assets
    for asset in assets:
        status, _, content = _get(behind_proxy, _resolve(page, asset))
        assert status == 200, asset
        assert content
    assert behind_proxy.outside_prefix == []


def test_state_and_an_artifact_load_through_a_prefix_proxy(behind_proxy) -> None:
    page = f"{PREFIX}/"
    status, _, body = _get(behind_proxy, _resolve(page, "api/state"))
    assert status == 200
    assert json.loads(body)["status"] == "ok"

    status, _, body = _get(behind_proxy, _resolve(page, "api/artifacts/intake"))
    assert status == 200
    artifacts = json.loads(body)["artifacts"]
    brief = next(a for a in artifacts if a["content_url"] and a["extension"] == ".md")

    status, headers, content = _get(behind_proxy, _resolve(page, brief["content_url"]))
    assert status == 200
    assert content
    assert behind_proxy.outside_prefix == []


def test_an_image_artifact_loads_through_a_prefix_proxy(behind_proxy) -> None:
    page = f"{PREFIX}/"
    _, _, body = _get(behind_proxy, _resolve(page, "api/artifacts/features"))
    image = next(a for a in json.loads(body)["artifacts"] if a["extension"] == ".png" and a["content_url"])
    status, headers, content = _get(behind_proxy, _resolve(page, image["content_url"]))
    assert status == 200
    assert headers["Content-Type"] == "image/png"
    assert content.startswith(b"\x89PNG")
