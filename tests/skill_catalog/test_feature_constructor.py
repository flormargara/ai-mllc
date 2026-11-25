"""`feature-constructor` audits target-free inside the `features` stage.

Seam: the audit script's command line (`scripts/audit_features.py`), run on small
local artifacts. A manifest without `target` is the target-free audit: health,
coverage, distributions and feature-feature redundancy only. A manifest with a
target keeps the supervised analyses. The script needs pandas, matplotlib and a
Parquet engine, as the skill does.
"""

import csv
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = REPO_ROOT / "skills" / "feature-constructor"
SCRIPT = SKILL_DIR / "scripts" / "audit_features.py"

ROWS = 40
FEATURES = ("feature_a", "feature_b")


def write_case(tmp: Path, *, with_target: bool) -> list[str]:
    """Write manifest, data and health artifacts; return the script's argv."""
    data_rows = []
    for i in range(ROWS):
        row = {"entity_id": i, "feature_a": float(i), "feature_b": float(2 * i + 1)}
        if with_target:
            row["target"] = float(i)  # perfectly tied to feature_a: a leakage signal
        data_rows.append(row)
    data = tmp / "data.csv"
    with data.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(data_rows[0]))
        writer.writeheader()
        writer.writerows(data_rows)

    health = tmp / "health.csv"
    with health.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow([
            "feature", "universe_rows", "output_rows", "null_count", "inf_count",
            "denominator_zero_count", "out_of_range_count", "distinct_count",
            "duplicate_grain_rows",
        ])
        for name in FEATURES:
            writer.writerow([name, ROWS, ROWS, 0, 0, 0, 0, ROWS, 0])

    manifest = {
        "title": "Auditoría",
        "grain_columns": ["entity_id"],
        "features": [
            {"name": name, "status": "CONSTRUIDA", "source_kind": "constructed"}
            for name in FEATURES
        ],
    }
    if with_target:
        manifest["target"] = {"column": "target", "type": "regression"}
    manifest_path = tmp / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    out = tmp / "out"
    return [
        sys.executable, str(SCRIPT), "--manifest", str(manifest_path),
        "--data", str(data), "--health", str(health), "--output-dir", str(out),
    ]


def run_audit(tmp: Path, *, with_target: bool) -> Path:
    pytest.importorskip("pandas")
    pytest.importorskip("matplotlib")
    pytest.importorskip("pyarrow")
    result = subprocess.run(write_case(tmp, with_target=with_target), capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return tmp / "out"


def test_a_manifest_without_target_audits_target_free(tmp_path):
    out = run_audit(tmp_path, with_target=False)
    verdicts = (out / "data" / "verdicts.csv").read_text(encoding="utf-8")
    report = (out / "feature_report.html").read_text(encoding="utf-8")
    pearson = (out / "data" / "pearson_correlations.csv").read_text(encoding="utf-8")

    assert "leakage" not in verdicts.lower()
    assert "target" not in pearson.splitlines()[0]
    assert "segmentada por target" not in report
    assert "sin target" in report


def test_the_target_free_audit_keeps_structural_checks(tmp_path):
    out = run_audit(tmp_path, with_target=False)
    verdicts = (out / "data" / "verdicts.csv").read_text(encoding="utf-8")

    assert "redundancia fuerte" in verdicts
    assert "CONSTRUIDA" in verdicts
    assert (out / "figures" / "health.png").is_file()
    assert (out / "figures" / "distribution_feature_a.png").is_file()


def test_a_manifest_with_target_keeps_the_supervised_audit(tmp_path):
    out = run_audit(tmp_path, with_target=True)
    verdicts = (out / "data" / "verdicts.csv").read_text(encoding="utf-8")

    assert "posible leakage fuerte con target" in verdicts


def test_the_skill_runs_target_free_in_the_features_stage():
    text = " ".join((SKILL_DIR / "SKILL.md").read_text(encoding="utf-8").split())
    match = re.search(r"## Modo(.*?)(?= ## |\Z)", text)
    assert match, "SKILL.md has no '## Modo' section"
    mode = match.group(1)
    assert "`features`" in mode and "sin target" in mode


def test_the_feature_engineer_invokes_the_constructor_target_free():
    text = (REPO_ROOT / "skills" / "athena-feature-engineer" / "SKILL.md").read_text(encoding="utf-8")
    match = re.search(r"^### 3b\..*?(?=^### |^## )", text, re.S | re.M)
    assert match, "athena-feature-engineer has no §3b"
    section = " ".join(match.group(0).split())
    assert "modo sin target" in section
    assert "cruza features con el target" not in section
