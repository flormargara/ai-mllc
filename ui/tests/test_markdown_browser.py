"""Markdown artifacts in a real browser engine (skipped where Playwright or Chromium is absent).

This is the check that cannot be made under Node: DOMPurify needs a real DOM, and an
attack that "does not execute" has to be observed in the engine that would run it.
"""

from __future__ import annotations

from pathlib import Path
from urllib.parse import urlsplit

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

HOSTILE = """\
# Informe

<script>window.__pwned = 'script'</script>

<img src="http://attacker.invalid/pixel.png" onerror="window.__pwned = 'onerror'">

<img src=x onerror="window.__pwned = 'onerror-bare'">

[clic](javascript:window.__pwned='link')

<a href="javascript:window.__pwned='anchor'" onclick="window.__pwned='onclick'">otro</a>

<svg onload="window.__pwned = 'svg'"><script>window.__pwned = 'svg-script'</script></svg>

<iframe src="http://attacker.invalid/frame"></iframe>

<form action="http://attacker.invalid/post"><input name="x"></form>

<style>@import url(http://attacker.invalid/x.css); body { display: none }</style>

<meta http-equiv="refresh" content="0; url=http://attacker.invalid/">

<div style="background:url(http://attacker.invalid/bg.png)">texto final</div>
"""


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as playwright:
        try:
            instance = playwright.chromium.launch()
        except Exception as error:  # the browser binary is not installed
            pytest.skip(f"Chromium is not available: {error}")
        yield instance
        instance.close()


@pytest.fixture
def page(browser, demo_panel, demo_project: Path):
    (demo_project / "mllc-artifacts" / "intake" / "hostil.md").write_text(HOSTILE, encoding="utf-8")
    context = browser.new_context()
    page = context.new_page()
    page.panel = demo_panel
    page.origin = f"http://{demo_panel.host}:{demo_panel.port}"
    page.requests = []
    page.dialogs = []
    page.on("request", lambda request: page.requests.append(request.url))
    page.on("dialog", lambda dialog: (page.dialogs.append(dialog.message), dialog.dismiss()))
    yield page
    context.close()


def _open(page, stage: str, file_name: str):
    """Open ``stage`` through its link, click the file in the list and return its drawn content."""
    page.goto(f"{page.origin}/#etapa={stage}")
    item = page.locator(f'.list li[data-artifact-path$="/{file_name}"] button.item-main')
    item.wait_for(timeout=10_000)
    item.click()
    body = page.locator(f'.viewer[data-viewer-key$="/{file_name}"] .markdown-body')
    body.wait_for(timeout=10_000)
    page.wait_for_function(
        "el => !el.textContent.includes('Cargando')", arg=body.element_handle(), timeout=10_000
    )
    return body


def _other_origins(page) -> list[str]:
    return [
        url
        for url in page.requests
        if urlsplit(url).scheme in ("http", "https") and not url.startswith(page.origin + "/")
    ]


def test_hostile_markdown_does_not_execute_or_reach_out(page) -> None:
    body = _open(page, "intake", "hostil.md")
    page.wait_for_timeout(500)  # give an image, frame or redirect time to fire

    assert page.evaluate("window.__pwned") is None
    assert page.dialogs == []
    assert _other_origins(page) == []
    assert page.url.startswith(page.origin + "/")

    html = body.inner_html()
    assert "texto final" in html and "Informe" in html
    for tag in ("script", "iframe", "form", "input", "style", "svg", "meta"):
        assert body.locator(tag).count() == 0, tag
    # An image survives only pointing at the panel's own copy of a project file.
    assert body.evaluate(
        "el => [...el.querySelectorAll('img')].map(i => i.getAttribute('src'))"
        ".filter(u => !(u || '').startsWith('api/artifact-content/'))"
    ) == []
    assert body.evaluate(
        "el => [...el.querySelectorAll('*')].flatMap(e => [...e.attributes].map(a => a.name))"
        ".filter(n => n.startsWith('on') || n === 'style')"
    ) == []
    assert body.evaluate(
        "el => [...el.querySelectorAll('[href],[src]')].map(e => e.getAttribute('href') || e.getAttribute('src'))"
        ".filter(u => /^\\s*(javascript|data|vbscript):/i.test(u))"
    ) == []


def test_clicking_what_is_left_of_a_hostile_link_runs_nothing(page) -> None:
    body = _open(page, "intake", "hostil.md")
    for link in body.locator("a").all():
        link.click(force=True, no_wait_after=True)
    page.wait_for_timeout(300)
    assert page.evaluate("window.__pwned") is None
    assert page.dialogs == []


def test_a_demo_document_renders_headings_tables_code_and_lists(page) -> None:
    body = _open(page, "observe", "universo.md")
    assert body.locator("h1").inner_text() == "Universo de observación"
    assert body.locator("h2").inner_text() == "Filtro del universo"
    assert "select cliente_id" in body.locator("pre code").inner_text()
    assert body.locator("ul li").count() == 2

    table = _open(page, "understand", "fuentes.md")
    assert table.locator("table th").all_inner_texts() == ["Fuente", "Grano", "Uso"]
    assert table.locator("table tbody tr").count() == 3


def test_the_page_makes_no_request_to_another_origin(page) -> None:
    _open(page, "understand", "fuentes.md")
    page.wait_for_timeout(2500)  # at least one polling round
    assert page.requests, "the page made no requests at all"
    assert _other_origins(page) == []
    assert {urlsplit(u).path for u in page.requests} >= {"/static/vendor/marked.js", "/static/vendor/purify.js"}
