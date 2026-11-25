"""How the panel serves images, text, csv and html artifacts."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote

import pytest
from mllc_core.operations import Core

from conftest import _serve, ref
from mllc_ui import artifact_types

serving = contextmanager(_serve)

TRUNCATED_HEADER = "X-Mllc-Truncated"
SHOWN_HEADER = "X-Mllc-Lines-Shown"


def _project(tmp_path: Path, files: dict[str, bytes]) -> Path:
    """A project whose intake result references every given file."""
    root = tmp_path / "project"
    for rel, data in files.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    core = Core(root / ".mllc")
    core.initialize()
    core.record_result(
        stage="intake",
        content={"conclusion": "Alcance acordado."},
        artifact_refs=tuple(ref(f) for f in files),
        expected_last_seq=core.journal.last_seq(),
    )
    return root


def _content(panel, path: str):
    return panel.get(f"/api/artifact-content/intake?path={quote(path, safe='')}")


def _csv(rows: int) -> bytes:
    return ("id,valor\n" + "".join(f"{i},{i * 2}\n" for i in range(1, rows))).encode()


def _policy(headers: dict[str, str]) -> dict[str, str]:
    """A Content-Security-Policy header as directive -> value."""
    parts = [p.strip() for p in headers["Content-Security-Policy"].split(";") if p.strip()]
    return {p.split(" ", 1)[0]: (p.split(" ", 1)[1] if " " in p else "") for p in parts}


# -- the demo ------------------------------------------------------------


def test_the_demo_has_a_plot_a_query_a_table_and_a_report_to_show(demo_panel) -> None:
    found = {
        a["extension"]
        for stage in ("features", "dataset", "model", "deploy")
        for a in demo_panel.get_json(f"/api/artifacts/{stage}")["artifacts"]
        if a["servable"]
    }
    assert {".png", ".sql", ".csv", ".html"} <= found


def test_the_demo_query_is_served_as_plain_text(demo_panel) -> None:
    sql = next(
        a for a in demo_panel.get_json("/api/artifacts/dataset")["artifacts"] if a["extension"] == ".sql"
    )
    status, headers, body = demo_panel.get("/" + sql["content_url"])
    assert status == 200
    assert headers["Content-Type"].startswith("text/plain")
    assert b"SELECT" in body.upper()


def test_the_demo_has_a_table_longer_than_the_preview(demo_panel) -> None:
    csv = next(
        a for a in demo_panel.get_json("/api/artifacts/dataset")["artifacts"] if a["extension"] == ".csv"
    )
    status, headers, body = demo_panel.get("/" + csv["content_url"])
    assert status == 200
    assert headers[TRUNCATED_HEADER] == "true"
    assert body.count(b"\n") <= artifact_types.CSV_MAX_LINES


# -- csv -----------------------------------------------------------------


def test_a_short_csv_is_sent_whole_and_not_marked_truncated(tmp_path: Path) -> None:
    data = _csv(10)
    root = _project(tmp_path, {"t.csv": data})
    with serving(root / ".mllc") as panel:
        status, headers, body = _content(panel, "t.csv")
    assert status == 200
    assert body == data
    assert headers[TRUNCATED_HEADER] == "false"
    assert headers["Content-Type"].startswith("text/csv")


def test_a_csv_with_exactly_the_limit_of_lines_is_not_truncated(tmp_path: Path) -> None:
    data = _csv(artifact_types.CSV_MAX_LINES)  # header + (limit - 1) rows = limit lines
    assert data.count(b"\n") == artifact_types.CSV_MAX_LINES
    root = _project(tmp_path, {"t.csv": data})
    with serving(root / ".mllc") as panel:
        _, headers, body = _content(panel, "t.csv")
    assert body == data
    assert headers[TRUNCATED_HEADER] == "false"


def test_a_long_csv_is_cut_to_its_first_lines_and_says_so(tmp_path: Path) -> None:
    data = _csv(artifact_types.CSV_MAX_LINES * 5)
    root = _project(tmp_path, {"t.csv": data})
    with serving(root / ".mllc") as panel:
        status, headers, body = _content(panel, "t.csv")
    assert status == 200
    lines = body.decode().splitlines()
    assert len(lines) == artifact_types.CSV_MAX_LINES
    assert lines[:3] == ["id,valor", "1,2", "2,4"]
    assert data.startswith(body)
    assert headers[TRUNCATED_HEADER] == "true"
    assert headers[SHOWN_HEADER] == str(artifact_types.CSV_MAX_LINES)


def test_a_huge_csv_is_never_sent_whole_nor_refused(tmp_path: Path) -> None:
    size = artifact_types.MAX_CONTENT_BYTES + 1024 * 1024
    root = _project(tmp_path, {"big.csv": b"a,b\n" + b"1,2\n" * (size // 4)})
    with serving(root / ".mllc") as panel:
        status, headers, body = _content(panel, "big.csv")
    assert status == 200
    assert headers[TRUNCATED_HEADER] == "true"
    assert len(body) <= artifact_types.CSV_MAX_BYTES
    assert len(body) < size // 10


def test_a_csv_of_very_long_lines_is_cut_by_size_and_at_a_line_end(tmp_path: Path) -> None:
    line = b"x" * 10_000 + b"\n"
    data = line * 100
    root = _project(tmp_path, {"wide.csv": data})
    with serving(root / ".mllc") as panel:
        _, headers, body = _content(panel, "wide.csv")
    assert headers[TRUNCATED_HEADER] == "true"
    assert len(body) <= artifact_types.CSV_MAX_BYTES
    assert body.endswith(b"\n")
    assert len(body) % len(line) == 0


def test_a_csv_that_is_one_endless_line_is_still_bounded(tmp_path: Path) -> None:
    root = _project(tmp_path, {"one.csv": b"x" * (artifact_types.CSV_MAX_BYTES * 3)})
    with serving(root / ".mllc") as panel:
        status, headers, body = _content(panel, "one.csv")
    assert status == 200
    assert headers[TRUNCATED_HEADER] == "true"
    assert 0 < len(body) <= artifact_types.CSV_MAX_BYTES


def test_a_csv_without_a_final_newline_or_with_crlf_keeps_its_lines(tmp_path: Path) -> None:
    root = _project(tmp_path, {"a.csv": b"a,b\r\n1,2", "b.csv": b"a,b\r\n1,2\r\n"})
    with serving(root / ".mllc") as panel:
        assert _content(panel, "a.csv")[2] == b"a,b\r\n1,2"
        assert _content(panel, "b.csv")[2] == b"a,b\r\n1,2\r\n"


def test_an_empty_csv_is_served_empty(tmp_path: Path) -> None:
    root = _project(tmp_path, {"e.csv": b""})
    with serving(root / ".mllc") as panel:
        status, headers, body = _content(panel, "e.csv")
    assert (status, body, headers[TRUNCATED_HEADER]) == (200, b"", "false")


def test_only_csv_files_are_truncated(tmp_path: Path) -> None:
    data = b"line\n" * (artifact_types.CSV_MAX_LINES * 3)
    root = _project(tmp_path, {"t.txt": data, "t.log": data, "t.sql": data})
    with serving(root / ".mllc") as panel:
        for name in ("t.txt", "t.log", "t.sql"):
            status, headers, body = _content(panel, name)
            assert (status, body) == (200, data)
            assert TRUNCATED_HEADER not in headers


# -- what each type is served as -----------------------------------------


@pytest.mark.parametrize(
    "name, content_type",
    [
        ("a.png", "image/png"),
        ("a.jpg", "image/jpeg"),
        ("a.svg", "image/svg+xml"),
        ("a.sql", "text/plain"),
        ("a.json", "application/json"),
        ("a.yml", "text/plain"),
        ("a.log", "text/plain"),
        ("a.txt", "text/plain"),
        ("a.csv", "text/csv"),
        ("a.html", "text/html"),
    ],
)
def test_each_type_is_served_with_its_content_type_and_no_sniffing(tmp_path: Path, name: str, content_type: str) -> None:
    root = _project(tmp_path, {name: b"x"})
    with serving(root / ".mllc") as panel:
        status, headers, _ = _content(panel, name)
    assert status == 200
    assert headers["Content-Type"].startswith(content_type)
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["Cache-Control"] == "no-store"
    assert "charset" in headers["Content-Type"] or content_type.startswith("image/")


@pytest.mark.parametrize("name", ["a.png", "a.jpg", "a.svg", "a.sql", "a.json", "a.yml", "a.log", "a.txt", "a.csv"])
def test_everything_but_html_is_served_in_a_sandbox_that_allows_nothing(tmp_path: Path, name: str) -> None:
    root = _project(tmp_path, {name: b"<svg><script>alert(1)</script></svg>"})
    with serving(root / ".mllc") as panel:
        _, headers, _ = _content(panel, name)
    policy = _policy(headers)
    assert policy["sandbox"] == ""  # a bare sandbox: no allow-scripts, no allow-same-origin
    assert policy["default-src"] == "'none'"
    assert "script-src" not in policy


def test_an_svg_with_a_script_is_served_without_any_right_to_run_it(tmp_path: Path) -> None:
    svg = b'<svg xmlns="http://www.w3.org/2000/svg"><script>parent.document.title="x"</script></svg>'
    root = _project(tmp_path, {"x.svg": svg})
    with serving(root / ".mllc") as panel:
        _, headers, body = _content(panel, "x.svg")
    assert body == svg  # the bytes are untouched: the browser is what refuses to run them
    assert _policy(headers)["sandbox"] == ""
    assert headers["Content-Type"].startswith("image/svg+xml")


def test_html_is_served_in_a_sandbox_without_the_pages_origin(tmp_path: Path) -> None:
    root = _project(tmp_path, {"r.html": b"<script>1</script>"})
    with serving(root / ".mllc") as panel:
        status, headers, body = _content(panel, "r.html")
    policy = _policy(headers)
    assert status == 200 and body == b"<script>1</script>"
    flags = policy["sandbox"].split()
    assert flags == ["allow-scripts"]  # reports and plots need scripts; never the page's origin
    assert policy["default-src"] == "'none'"  # no network, no frames, no forms
    assert policy["frame-ancestors"] == "'self'"


def test_html_may_be_framed_only_by_the_panel(tmp_path: Path) -> None:
    root = _project(tmp_path, {"r.html": b"<p>x</p>"})
    with serving(root / ".mllc") as panel:
        _, headers, _ = _content(panel, "r.html")
    assert _policy(headers)["frame-ancestors"] == "'self'"


# -- what is never served -------------------------------------------------


@pytest.mark.parametrize("name", ["n.ipynb", "n.py", "n.pkl", "n.parquet", "n.svgz", "n.html.txt.bak", "n"])
def test_an_unknown_type_is_listed_but_its_content_is_not_served(tmp_path: Path, name: str) -> None:
    root = _project(tmp_path, {name: b"SECRETO"})
    with serving(root / ".mllc") as panel:
        (artifact,) = panel.get_json("/api/artifacts/intake")["artifacts"]
        status, _, body = _content(panel, name)
    assert artifact["state"] == "found"
    assert artifact["servable"] is False and artifact["content_url"] is None
    assert status == 404
    assert b"SECRETO" not in body


# -- the page -------------------------------------------------------------


def test_the_page_may_show_served_images_and_frame_served_reports(demo_panel) -> None:
    _, headers, _ = demo_panel.get("/")
    policy = _policy(headers)
    assert "'self'" in policy["img-src"].split()
    allowed_frames = policy.get("frame-src", policy["default-src"]).split()
    assert "'self'" in allowed_frames
    assert "'none'" not in allowed_frames


def test_the_page_links_the_styles_of_the_file_renderers(demo_panel) -> None:
    html = demo_panel.get("/")[2].decode("utf-8")
    assert "static/css/content.css" in html
    status, headers, body = demo_panel.get("/static/css/content.css")
    assert status == 200 and headers["Content-Type"].startswith("text/css")
    css = body.decode("utf-8")
    for selector in (".markdown-body", ".artifact-image", ".artifact-text", ".artifact-frame"):
        assert selector in css, selector
