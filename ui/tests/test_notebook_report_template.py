"""The report the `notebook-report` template produces, as the tracking panel shows it.

The panel draws a markdown artifact through the vendored `marked`, and draws an
image only when it is a servable file of the stage. This test takes the template
exactly as the skill ships it, places it (with its figures) in a stage's
artifacts directory, and follows the panel's own logic: the report is listed,
its text is parsed to headings, tables and code, and every image resolves to a
URL the panel serves as an image.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

NODE = shutil.which("node")
REPO = Path(__file__).resolve().parents[2]
ASSETS = REPO / "skills" / "notebook-report" / "assets"
HELPER = Path(__file__).resolve().parent / "js" / "render_report.mjs"
STAGE = "model"


@pytest.fixture
def report_stage(demo_project: Path) -> Path:
    """The model stage's artifacts directory, holding the template and its figures."""
    stage_dir = demo_project / "mllc-artifacts" / STAGE / "reporte-ejemplo"
    shutil.copytree(ASSETS, stage_dir)
    (stage_dir / "report-template.md").rename(stage_dir / "reporte.md")
    return stage_dir


def _listing(panel) -> dict[str, dict]:
    return {a["path"]: a for a in panel.get_json(f"/api/artifacts/{STAGE}")["artifacts"]}


def test_the_report_and_its_figures_are_listed_and_servable(demo_panel, report_stage: Path) -> None:
    listing = _listing(demo_panel)
    report = listing[f"mllc-artifacts/{STAGE}/reporte-ejemplo/reporte.md"]
    figure = listing[f"mllc-artifacts/{STAGE}/reporte-ejemplo/reporte_figuras/figura-1.png"]
    assert report["servable"] and report["state"] == "found"
    assert figure["servable"] and figure["state"] == "found"


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_the_report_is_drawn_with_its_structure_and_every_image_is_served(
    demo_panel, report_stage: Path
) -> None:
    report = _listing(demo_panel)[f"mllc-artifacts/{STAGE}/reporte-ejemplo/reporte.md"]
    text = (report_stage / "reporte.md").read_text(encoding="utf-8")

    result = subprocess.run(
        [NODE, str(HELPER)],
        input=json.dumps({"text": text, "artifact": report}),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    drawn = json.loads(result.stdout)

    # Narrative, summarised code, output, table: what makes it read like a notebook.
    for tag in ("<h1", "<h2", "<table", "<pre><code class=\"language-python\"", "<p>"):
        assert tag in drawn["html"], tag
    assert "<script" not in drawn["html"].lower()

    assert drawn["images"], "the template embeds a plot"
    for image in drawn["images"]:
        assert image["url"], f"the panel cannot resolve {image['src']!r}"
        status, headers, body = demo_panel.get("/" + image["url"])
        assert status == 200, image
        assert headers["Content-Type"] == "image/png"
        assert body == (report_stage / "reporte_figuras" / "figura-1.png").read_bytes()
