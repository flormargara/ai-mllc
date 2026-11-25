"""What a stage's skill receives from earlier stages, through the core CLI.

The engineered context carries the artifact references of every result on
the current path — not only the immediate predecessor's — plus an
orientation block, so a skill never searches the filesystem for what other
stages did. Anything beyond that is asked for on demand through
``inspect --stage`` or ``inspect --result-id``. The opaque payload never
rides in the context.
"""

from __future__ import annotations

import json

from mllc_core.cli import main


def _run(capsys, argv):
    exit_code = main(argv)
    captured = capsys.readouterr()
    return exit_code, json.loads(captured.out)


def _ref(stage: str, name: str) -> dict:
    return {
        "location": f"mllc-artifacts/{stage}/{name}",
        "description": f"{name} from {stage}",
        "skill": f"{stage}-skill",
    }


class Initiative:
    """Drives one initiative through the core CLI only."""

    def __init__(self, tmp_path, capsys) -> None:
        self.root = str(tmp_path / ".mllc")
        self.capsys = capsys
        self.run("initialize")

    def run(self, *argv: str):
        return _run(self.capsys, ["--root", self.root, *argv])

    def last_seq(self) -> int:
        _, out = self.run("inspect")
        return out["last_seq"]

    def record(self, stage: str, refs=(), depends_on=()) -> str:
        code, out = self.run(
            "record-result",
            "--stage", stage,
            "--content", json.dumps(
                {"conclusion": f"{stage} conclusion", "_payload": f"{stage} opaque"}
            ),
            "--depends-on", json.dumps(list(depends_on)),
            "--artifact-refs", json.dumps(list(refs)),
            "--expected-last-seq", str(self.last_seq()),
        )
        assert code == 0, out
        return out["result_id"]

    def decide(self, result_id: str, decision: str) -> None:
        code, out = self.run(
            "decide",
            "--result-id", result_id,
            "--decision", decision,
            "--decided-by", "data_scientist",
            "--expected-last-seq", str(self.last_seq()),
        )
        assert code == 0, out

    def close(self, stage: str, refs=(), depends_on=()) -> str:
        result_id = self.record(stage, refs, depends_on)
        self.decide(result_id, "seleccionar" if stage == "model" else "aceptar")
        return result_id

    def context(self, stage: str) -> dict:
        code, out = self.run("compose-context", "--stage", stage)
        assert code == 0, out
        return out


def _stored(*refs: dict) -> list[dict]:
    """Refs as the core stores them: as declared, stamped not automatic."""
    return [{**ref, "auto": False} for ref in refs]


def _refs_by_stage(ctx: dict) -> dict[str, list[dict]]:
    return {group["stage"]: group["refs"] for group in ctx["artifact_refs"]}


def test_dataset_context_carries_observe_refs_two_stages_back(tmp_path, capsys):
    it = Initiative(tmp_path, capsys)
    it.close("intake", [_ref("intake", "brief.md")])
    it.close("understand", [_ref("understand", "eda.html")])
    observe_refs = [_ref("observe", "universe_train.sql"), _ref("observe", "universe_score.sql")]
    observe_id = it.close("observe", observe_refs)
    it.close("features", [_ref("features", "block_a.sql")])

    ctx = it.context("dataset")

    groups = {g["stage"]: g for g in ctx["artifact_refs"]}
    assert groups["observe"]["result_id"] == observe_id
    # Refs travel exactly as the core stored them.
    assert groups["observe"]["refs"] == _stored(*observe_refs)
    assert list(groups) == ["intake", "understand", "observe", "features"]


def test_superseded_and_discarded_results_contribute_no_refs(tmp_path, capsys):
    it = Initiative(tmp_path, capsys)
    it.close("intake")
    it.close("understand")
    it.close("observe", [_ref("observe", "old_universe.sql")])
    current_id = it.close("observe", [_ref("observe", "new_universe.sql")])
    discarded_id = it.record("observe", [_ref("observe", "rejected_universe.sql")])
    it.decide(discarded_id, "descartar")

    ctx = it.context("features")

    assert _refs_by_stage(ctx)["observe"] == _stored(_ref("observe", "new_universe.sql"))
    assert [g["result_id"] for g in ctx["artifact_refs"] if g["stage"] == "observe"] == [
        current_id
    ]
    serialized = json.dumps(ctx)
    assert "old_universe.sql" not in serialized
    assert "rejected_universe.sql" not in serialized


def test_context_orients_the_skill_on_stages_and_where_the_initiative_stands(
    tmp_path, capsys
):
    it = Initiative(tmp_path, capsys)
    intake_id = it.close("intake")
    understand_id = it.close("understand")
    in_progress_id = it.record("observe")

    ctx = it.context("observe")

    orientation = ctx["orientation"]
    assert orientation["current_stage"] == "observe"
    stages = {s["stage"]: s for s in orientation["stages"]}
    assert list(stages) == [
        "intake", "understand", "observe", "features", "dataset", "model", "deploy"
    ]
    assert stages["intake"]["status"] == "cerrada"
    assert stages["intake"]["current_result_id"] == intake_id
    assert stages["understand"]["current_result_id"] == understand_id
    assert stages["observe"]["status"] == "en_curso"
    assert stages["observe"]["current_result_id"] is None
    assert stages["observe"]["result_ids"] == [in_progress_id]
    assert stages["features"]["status"] == "sin_iniciar"
    assert stages["deploy"]["optional"] is True
    assert stages["model"]["optional"] is False
    # Where the stage's artifacts live, and how to ask for more.
    assert orientation["artifacts"]["root"] == "mllc-artifacts"
    assert orientation["artifacts"]["stage_dir"] == "mllc-artifacts/observe"
    more = " ".join(orientation["more_context"].values())
    assert "inspect --stage" in more
    assert "inspect --result-id" in more
    assert "state" in orientation


def test_context_never_carries_an_opaque_payload(tmp_path, capsys):
    it = Initiative(tmp_path, capsys)
    for stage in ("intake", "understand", "observe", "features"):
        it.close(stage, [_ref(stage, "out.md")])
    it.record("dataset", [_ref("dataset", "draft.parquet")])

    serialized = json.dumps(it.context("dataset"))

    for stage in ("intake", "understand", "observe", "features", "dataset"):
        assert f"{stage} opaque" not in serialized
    assert '"_payload"' not in serialized


def test_inspect_stage_returns_the_current_result_complete(tmp_path, capsys):
    it = Initiative(tmp_path, capsys)
    it.close("intake")
    it.close("understand")
    it.close("observe", [_ref("observe", "old.sql")])
    refs = [_ref("observe", "universe.sql")]
    current_id = it.close("observe", refs)

    code, out = it.run("inspect", "--stage", "observe")

    assert code == 0
    assert out["result_id"] == current_id
    assert out["stage"] == "observe"
    assert out["selection"] == "vigente"
    assert out["artifact_refs"] == _stored(*refs)
    assert out["content"]["_payload"] == "observe opaque"
    assert out["content"]["conclusion"] == "observe conclusion"


def test_inspect_result_id_returns_that_result_whatever_its_selection(tmp_path, capsys):
    it = Initiative(tmp_path, capsys)
    old_id = it.close("intake", [_ref("intake", "v1.md")])
    it.close("intake", [_ref("intake", "v2.md")])

    code, out = it.run("inspect", "--result-id", old_id)

    assert code == 0
    assert out["result_id"] == old_id
    assert out["selection"] == "sustituido"
    assert out["artifact_refs"] == _stored(_ref("intake", "v1.md"))
    assert out["content"]["_payload"] == "intake opaque"


def test_inspect_unknown_result_id_is_a_structured_not_found(tmp_path, capsys):
    it = Initiative(tmp_path, capsys)
    it.close("intake")

    code, out = it.run("inspect", "--result-id", "result_doesnotexist")

    assert code == 1
    assert out["error"] == "not_found"
    assert out["details"]["result_id"] == "result_doesnotexist"


def test_inspect_unknown_stage_is_a_structured_validation_error(tmp_path, capsys):
    it = Initiative(tmp_path, capsys)

    code, out = it.run("inspect", "--stage", "not-a-stage")

    assert code == 1
    assert out["error"] == "validation_error"
    assert out["details"]["stage"] == "not-a-stage"


def test_inspect_stage_without_a_current_result_is_not_found_and_names_its_results(
    tmp_path, capsys
):
    it = Initiative(tmp_path, capsys)
    draft_id = it.record("intake")

    code, out = it.run("inspect", "--stage", "intake")

    assert code == 1
    assert out["error"] == "not_found"
    assert out["details"]["stage"] == "intake"
    # The results still on the table, so the caller can ask for one by id.
    assert out["details"]["result_ids"] == [draft_id]


def test_inspect_stage_and_result_id_are_mutually_exclusive(tmp_path, capsys):
    it = Initiative(tmp_path, capsys)
    import pytest

    with pytest.raises(SystemExit):
        main(["--root", it.root, "inspect", "--stage", "intake", "--result-id", "x"])
    capsys.readouterr()
