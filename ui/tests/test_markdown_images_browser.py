"""Images inside a markdown artifact, in a real browser engine (skipped without Playwright or Chromium)."""

from __future__ import annotations

from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

WITH_IMAGE = """\
# Comparación con plot

![Curva ROC](curva_roc.png)

![Importancia](../features/importancia.png)

![externa](http://attacker.invalid/pixel.png)

![protocolo](//attacker.invalid/pixel.png)

![incrustada](data:image/png;base64,iVBORw0KGgo=)

![fuera](../../../../etc/passwd.png)

texto final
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
    (demo_project / "mllc-artifacts" / "model" / "con_imagen.md").write_text(WITH_IMAGE, encoding="utf-8")
    context = browser.new_context()
    page = context.new_page()
    page.origin = f"http://{demo_panel.host}:{demo_panel.port}"
    page.requests = []
    page.on("request", lambda request: page.requests.append(request.url))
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


def test_images_of_the_project_are_drawn_and_nothing_else_is(page) -> None:
    body = _open(page, "model", "con_imagen.md")
    images = body.locator("img")
    assert [i.get_attribute("alt") for i in images.all()] == ["Curva ROC", "Importancia"], body.inner_html()
    for image in images.all():
        page.wait_for_function("img => img.complete", arg=image.element_handle(), timeout=5_000)
        assert image.evaluate("img => img.naturalWidth") > 0, image.get_attribute("src")
    assert "texto final" in body.inner_text()
    assert [u for u in page.requests if not u.startswith(page.origin + "/")] == []
    assert not any("passwd" in u for u in page.requests)
