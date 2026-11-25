"""Contour walk for the Cursor behavioral acceptance of the MLLC contour.

Usage, from the root of a scratch project bootstrapped with
``adapters/cursor/bootstrap.sh`` and with no initiative yet:

    python3 /path/to/pr-ai-mllc/scripts/acceptance/cursor_contour_walk.py

It walks the six stages through ``mllc-core`` with the Cursor surface's paths,
writes stand-in artifacts under each stage's assigned location, and checks what
the contour promises at every step: the binding and artifact location come from
the core, the context carries the current path's references and orientation,
outputs are recorded with description and skill, unreferenced files are
auto-registered to the nuclear skill, and ``scratch/`` is never registered.
Modeling is closed three ways: with no solution selected, inconclusive, and
with a selected solution. It then drives the ``config`` commands the
``/mllc-config`` token uses.

The artifacts are placeholders: this exercises the contour, not the scientific
work of the bound skills. Exits non-zero when any check fails.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

CONTEXT_PATHS = ["--config-dir", ".cursor", "--artifact-root", "mllc-artifacts"]
CONFIG_PATHS = [
    "--config-dir", ".cursor",
    "--skills-dir", ".cursor/skills",
    "--constitution-file", ".cursor/rules/mllc-constitution-local.mdc",
]
STAGES = ["intake", "understand", "observe", "features", "dataset", "model"]


class Artifact(NamedTuple):
    name: str
    description: str
    skill: str


ARTIFACTS = {
    "intake": [],
    "understand": [
        Artifact("sources.md", "Candidate lake sources with coverage and grain", "athena-lake-explorer"),
        Artifact("query_01_coverage.sql", "Monthly coverage of active customers", "athena-lake-explorer"),
    ],
    "observe": [
        Artifact("universe_training.sql", "Training universe with cutoff date and target",
                 "training-universe-builder"),
        Artifact("universe_validation.sql", "Temporal holdout validation universe", "training-universe-builder"),
        Artifact("universe_scoring.sql", "Scoring universe", "training-universe-builder"),
        Artifact("target_report.md", "Target prevalence per cutoff", "notebook-report"),
    ],
    "features": [
        Artifact("feature_catalog.md", "Feature catalog with states and discard reasons", "feature-builder"),
        Artifact("sql/approved/f_tx_90d.sql", "90-day transactional feature block, as-of the cutoff",
                 "feature-constructor"),
        Artifact("basic_filter.md", "Target-free basic filter: coverage, near-zero variance, redundancy",
                 "feature-selection"),
    ],
    "dataset": [
        Artifact("assembly.sql", "Joins the universe with the enabled feature blocks", "modeling-dataset-builder"),
        Artifact("matrix_review.md", "Matrix review: rows, columns, balance and integrity checks", "notebook-report"),
    ],
    "model": [
        Artifact("LEADERBOARD.md", "Experiment leaderboard against the validation arbiter", "ml-modeling-lab"),
        Artifact("experiments/exp_003_feature_selection/run.py", "Predictive feature selection experiment",
                 "ml-modeling-lab"),
        Artifact("predictive_selection.md", "Feature set chosen by predictive selection, with its evidence",
                 "feature-selection"),
    ],
}

MODEL_CLOSES = [
    ("descartar", "sin solución seleccionada: evidence suffices, no candidate chosen"),
    ("descartar", "inconcluso: evidence missing; return to features"),
    ("seleccionar", None),
]

failures: list[str] = []


def mllc_core(*args: str, ok: bool = True) -> tuple[int, dict]:
    """Run one mllc-core command; with ``ok``, stop the walk on a rejection."""
    proc = subprocess.run(["mllc-core", *args], capture_output=True, text=True)
    try:
        out = json.loads(proc.stdout)
    except json.JSONDecodeError:
        sys.exit(f"mllc-core {args[0]} printed no JSON (exit {proc.returncode}): {proc.stderr.strip()}")
    if ok and proc.returncode != 0:
        sys.exit(f"mllc-core {args[0]} rejected: {out}")
    return proc.returncode, out


def check(cond: bool, msg: str) -> None:
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        failures.append(msg)


def last_seq() -> str:
    return str(mllc_core("inspect")[1]["last_seq"])


def write(path: str, text: str) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def check_context(stage: str, binding: dict) -> str:
    """Check the stage's engineered context and return its artifact directory."""
    _, ctx = mllc_core("compose-context", "--stage", stage, *CONTEXT_PATHS)
    check(ctx["binding"]["nuclear"] == binding["nuclear"], f"binding nuclear = {ctx['binding']['nuclear']}")
    check(ctx["binding"]["support"] == binding["support"], "binding support matches the project's binding")
    stage_dir = ctx["artifact_location"]["stage_dir"]
    check(stage_dir == f"mllc-artifacts/{stage}", f"artifact location = {stage_dir}")
    check(ctx["orientation"]["current_stage"] == stage, f"orientation.current_stage = {stage}")
    groups = {group["stage"]: group for group in ctx["artifact_refs"]}
    prior = [s for s in STAGES[: STAGES.index(stage)] if ARTIFACTS[s]]
    check(all(s in groups for s in prior), f"context carries refs of prior stages {prior}")
    if stage == "dataset":
        locations = [ref["location"] for ref in groups["observe"]["refs"]]
        check(any(loc.endswith("universe_training.sql") for loc in locations), "dataset sees observe's universe SQL")
        rc, observe = mllc_core("inspect", "--stage", "observe", ok=False)
        check(rc == 0 and observe["content"]["payload"]["stage"] == "observe",
              "inspect --stage observe returns the full result")
    return stage_dir


def record(stage: str, stage_dir: str, binding: dict, depends_on: str | None) -> str:
    """Write the stage's artifacts, record its result with them as refs, and check what was kept."""
    refs = []
    for artifact in ARTIFACTS[stage]:
        location = f"{stage_dir}/{artifact.name}"
        write(location, f"-- {artifact.description}\n")
        refs.append({"location": location, "description": artifact.description, "skill": artifact.skill})
    content = {"conclusion": f"Placeholder close of {stage}", "payload": {"stage": stage}}
    args = ["record-result", "--stage", stage, *CONTEXT_PATHS, "--content", json.dumps(content),
            "--artifact-refs", json.dumps(refs), "--expected-last-seq", last_seq()]
    if depends_on:
        args += ["--depends-on", json.dumps([depends_on])]
    result_id = mllc_core(*args)[1]["result_id"]
    _, result = mllc_core("inspect", "--result-id", result_id)
    explicit = [ref for ref in result["artifact_refs"] if not ref["auto"]]
    check(len(explicit) == len(refs) and all(ref["description"] and ref["skill"] for ref in explicit),
          "every output is recorded with description and skill")
    check(result["binding"]["nuclear"] == binding["nuclear"], "the result header keeps the effective binding")
    return result_id


def check_registration_edges(stage_dir: str, depends_on: str) -> None:
    """Refuse a malformed ref, and leave an unreferenced output and a scratch file for the next record."""
    write(f"{stage_dir}/family_manifest.csv", "family,member\n")
    write(f"{stage_dir}/scratch/tmp_probe.sql", "select 1\n")
    rc, err = mllc_core("record-result", "--stage", "features", *CONTEXT_PATHS, "--content", "{}",
                        "--artifact-refs", json.dumps([{"location": f"{stage_dir}/x.md"}]),
                        "--depends-on", json.dumps([depends_on]), "--expected-last-seq", last_seq(), ok=False)
    check(rc == 1 and err["error"] == "validation_error", "a ref without description or skill is rejected")


def check_auto_registration(result_id: str, binding: dict) -> None:
    refs = mllc_core("inspect", "--result-id", result_id)[1]["artifact_refs"]
    auto = [ref for ref in refs if ref["auto"]]
    check(any(ref["location"].endswith("family_manifest.csv") for ref in auto),
          "an unreferenced output is auto-registered")
    check(all(ref["skill"] == binding["nuclear"] for ref in auto), "auto-registered outputs go to the nuclear skill")
    check(not any("/scratch/" in ref["location"] for ref in refs), "scratch/ is never registered")


def decide(result_id: str, decision: str, rationale: str | None = None) -> None:
    args = ["decide", "--result-id", result_id, "--decision", decision, "--decided-by", "data_scientist",
            "--expected-last-seq", last_seq()]
    if rationale:
        args += ["--rationale", rationale]
    mllc_core(*args)


def walk_model(binding: dict, dataset_id: str) -> None:
    """Close Modeling with no solution, inconclusive, then with a selected solution."""
    for decision, rationale in MODEL_CLOSES:
        print(f"== model ({rationale or 'selected solution'})")
        stage_dir = check_context("model", binding)
        result_id = record("model", stage_dir, binding, dataset_id)
        decide(result_id, decision, rationale)
        _, view = mllc_core("inspect")
        if decision == "seleccionar":
            check(view["next_recommended_stage"] is None, "the walk ends with no recommended stage")
            check(view["optional_next_stage"] == "deploy", "deploy is offered after a selected solution")
        else:
            check(view["optional_next_stage"] is None, "a no-solution close produces no model handoff")
            check(view["next_recommended_stage"] == "model", "Modeling stays open after a no-solution close")
    check(len(view["current_path"]) == len(STAGES), f"the current path has {len(view['current_path'])} results")


def check_config() -> None:
    print("== /mllc-config commands")
    rc, shown = mllc_core("config", "show", *CONFIG_PATHS, ok=False)
    check(rc == 0 and set(shown["binding"]["stages"]) >= set(STAGES), "config show returns every stage's binding")
    check(rc == 0 and len(shown["catalog"]["rules"]) > 0, "config show returns the golden rule catalog")
    bindings_file = Path(".cursor/mllc-bindings.json")
    before = bindings_file.read_bytes()
    rc, err = mllc_core("config", "set-binding", "--stage", "model", "--nuclear", "no-such-skill", *CONFIG_PATHS,
                        ok=False)
    check(rc == 1 and bindings_file.read_bytes() == before, "an unprovisioned skill is rejected and nothing is written")
    mllc_core("config", "set-binding", "--stage", "model", "--nuclear", "ml-modeling-lab",
              "--support", '["feature-selection"]', *CONFIG_PATHS)
    _, ctx = mllc_core("compose-context", "--stage", "model", *CONTEXT_PATHS)
    check(ctx["binding"]["support"] == ["feature-selection"], "a changed binding reaches the next context")
    rc, valid = mllc_core("config", "validate", *CONFIG_PATHS, ok=False)
    check(rc == 0 and valid["valid"], "config validate is clean after the change")
    bindings_file.write_bytes(before)


def main() -> int:
    bindings = json.loads(Path(".cursor/mllc-bindings.json").read_text())["bindings"]
    mllc_core("initialize")
    previous = None
    for stage in STAGES[:-1]:
        print(f"== {stage}")
        binding = bindings[stage]
        stage_dir = check_context(stage, binding)
        if stage == "features":
            check_registration_edges(stage_dir, previous)
        result_id = record(stage, stage_dir, binding, previous)
        if stage == "features":
            check_auto_registration(result_id, binding)
        decide(result_id, "aceptar")
        previous = result_id
    walk_model(bindings["model"], previous)
    check_config()
    print(f"{len(failures)} check(s) failed" if failures else "all checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
