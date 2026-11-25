"""The page ships its markdown libraries itself and asks nothing of any other origin."""

from __future__ import annotations

import re
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "src" / "mllc_ui" / "static"


def _page(demo_panel) -> str:
    return demo_panel.get("/")[2].decode("utf-8")


def test_the_page_loads_the_vendored_libraries_before_its_own_script(demo_panel) -> None:
    html = _page(demo_panel)
    scripts = re.findall(r'<script[^>]*\bsrc="([^"]+)"', html)
    assert "static/vendor/marked.js" in scripts and "static/vendor/purify.js" in scripts
    main = scripts.index("static/js/main.js")
    assert scripts.index("static/vendor/marked.js") < main
    assert scripts.index("static/vendor/purify.js") < main


def test_the_vendored_libraries_are_served_as_scripts_from_the_panel(demo_panel) -> None:
    for name in ("marked.js", "purify.js"):
        status, headers, body = demo_panel.get(f"/static/vendor/{name}")
        assert status == 200
        assert headers["Content-Type"].startswith("text/javascript")
        assert body == (STATIC / "vendor" / name).read_bytes()


def test_everything_the_page_references_is_on_its_own_origin(demo_panel) -> None:
    html = _page(demo_panel)
    for url in re.findall(r'(?:src|href|action|data)="([^"]*)"', html):
        assert url.startswith("static/"), url
    assert not re.search(r"https?://|//cdn|@import", html)


def test_no_script_of_the_page_fetches_from_another_origin() -> None:
    own = [p for p in (STATIC / "js").rglob("*.js")] + [p for p in (STATIC / "css").glob("*.css")]
    for path in own:
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"https?://", text), path.name
        assert "@import" not in text, path.name


def test_the_vendored_files_are_shipped_with_the_package() -> None:
    pyproject = (STATIC.parents[2] / "pyproject.toml").read_text(encoding="utf-8")
    assert '"static/vendor/*"' in pyproject


def test_the_demo_has_markdown_with_headings_tables_code_and_lists(demo_project: Path) -> None:
    documents = [p.read_text(encoding="utf-8") for p in (demo_project / "mllc-artifacts").rglob("*.md")]
    assert any(re.search(r"^#{1,2} ", d, re.MULTILINE) for d in documents)
    assert any(re.search(r"^\|.*\|\n\|[-| :]+\|", d, re.MULTILINE) for d in documents)
    assert any(re.search(r"^```\w*\n.*\n```", d, re.MULTILINE | re.DOTALL) for d in documents)
    assert any(re.search(r"^- \S", d, re.MULTILINE) for d in documents)
