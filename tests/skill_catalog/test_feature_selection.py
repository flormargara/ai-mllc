"""The `feature-selection` support skill: two modes, one contract with the lab, bound.

Checked through the shared source (`skills/`), the lint's public entry point and
the reference binding files each harness ships.
"""

import json
import re
from pathlib import Path

import pytest

from catalog_lint import VERBATIM_SKILLS, lint_catalog

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = REPO_ROOT / "skills" / "feature-selection"
SKILL = SKILL_DIR / "SKILL.md"
BINDING_FILES = sorted((REPO_ROOT / "adapters").glob("*/bindings.json"))


def body() -> str:
    return SKILL.read_text(encoding="utf-8")


def whole_skill() -> str:
    return "\n".join(p.read_text(encoding="utf-8") for p in sorted(SKILL_DIR.rglob("*.md")))


def section(title: str) -> str:
    """The text under a `## <title>` heading, up to the next `## ` heading."""
    match = re.search(rf"^## {re.escape(title)}\s*\n(.*?)(?=^## |\Z)", body(), re.S | re.M)
    assert match, f"SKILL.md has no '## {title}' section"
    return " ".join(match.group(1).split())


def frontmatter_description() -> str:
    block = re.match(r"---\n(.*?)\n---\n", body(), re.S)
    assert block, "SKILL.md has no frontmatter"
    match = re.search(r"^description:\s*>?\s*\n?((?:[ \t]+.*\n?|\n)+|.*)", block.group(1), re.M)
    assert match
    return " ".join(match.group(1).split())


# --- presence and hygiene ----------------------------------------------------


def test_the_skill_is_in_the_shared_source():
    assert SKILL.is_file()
    assert "name: feature-selection" in body()


def test_the_skill_is_not_exempt_from_any_lint_rule():
    assert "feature-selection" not in VERBATIM_SKILLS
    own = [v for v in lint_catalog(REPO_ROOT / "skills") if v.file.startswith("skills/feature-selection/")]
    assert own == [], [str(v) for v in own]


def test_the_description_is_in_english():
    description = frontmatter_description()
    assert description.isascii(), description
    spanish = {"el", "la", "los", "las", "para", "con", "una", "del", "que", "por", "desde", "de"}
    words = {w.lower() for w in re.findall(r"[A-Za-z]+", description)}
    assert not (spanish & words), sorted(spanish & words)


def test_the_skill_names_no_location_of_its_own_and_no_next_skill():
    text = whole_skill()
    assert "mllc-artifacts" not in text
    assert "scratch/" in text, "temporaries go to scratch/ inside the location the caller gives"
    assert "artifact_location" in text
    assert "jupyter-notebook" not in text


# --- the mode comes from the stage of the context ----------------------------


def test_the_mode_is_chosen_by_the_stage_of_the_context():
    text = section("Modo")
    assert "etapa" in text
    assert "`features`" in text and "`model`" in text
    assert "sin target" in text.lower() and "predictivo" in text.lower()
    # The caller does not pick the mode by asking for it; an unexpected stage is not guessed.
    assert "no lo elijas" in text.lower() or "no lo adivines" in text.lower()


def test_the_no_target_mode_declares_it_never_reads_the_target():
    text = section("Modo sin target")
    assert "nunca lee el target" in text.lower()
    for criterion in ("cobertura", "varianza", "leakage", "redundancia"):
        assert criterion in text.lower(), criterion


def test_the_no_target_mode_stops_if_the_target_is_among_the_inputs():
    text = section("Modo sin target").lower()
    assert "columna" in text and "target" in text
    assert "no la abras" in text or "no la cargues" in text


# --- the predictive mode and its contract with the lab -----------------------


def test_the_predictive_mode_documents_what_it_receives_from_the_lab():
    text = section("Modo predictivo").lower()
    for received in ("revisión de la matriz", "esquema de búsqueda", "líder vigente", "métrica primaria"):
        assert received in text, received


def test_the_predictive_mode_documents_what_it_returns_to_the_lab():
    text = section("Modo predictivo").lower()
    assert "set elegido" in text
    assert "notebook-report" in text
    assert "evidencia" in text
    for kind in ("importancias", "curvas", "estabilidad"):
        assert kind in text, kind


def test_the_predictive_mode_never_evaluates_against_the_arbiter():
    text = section("Modo predictivo").lower()
    assert "árbitro" in text
    assert "nunca" in text
    assert "dentro del esquema de búsqueda" in text
    # The single evaluation against the arbiter belongs to the lab, not to this skill.
    assert "el laboratorio" in text


def test_the_predictive_mode_does_not_register_or_decide():
    text = section("Modo predictivo").lower()
    assert "registra" in text, "the lab registers the selection as an experiment"
    assert "base = líder" in text or "base es el líder" in text


# --- the method catalog is a reference, with no default ----------------------


def test_the_catalog_lists_the_reference_methods():
    text = section("Catálogo de métodos").lower()
    for method in ("filtro", "permutación", "ablation por familia", "rfe", "l1", "stability selection"):
        assert method in text, method


def test_the_catalog_imposes_no_default_and_the_method_is_chosen_with_the_data_scientist():
    text = section("Catálogo de métodos").lower()
    assert "sin default" in text or "no hay método por defecto" in text
    assert "data scientist" in text


# --- the evidence is delivered with notebook-report --------------------------


def test_the_evidence_is_delivered_with_the_notebook_report_skill():
    text = section("Evidencia").lower()
    assert "notebook-report" in text
    assert "stage_dir" in text or "ubicación" in text
    assert "scratch/" in whole_skill()


def test_the_skill_closes_by_handing_back_without_declaring_the_stage_closed():
    text = section("Cierre").lower()
    assert "referencias" in text
    assert "no declares" in text or "no cierras" in text


# --- bindings ----------------------------------------------------------------


@pytest.mark.parametrize("path", BINDING_FILES, ids=lambda p: p.parent.name)
def test_reference_bindings_list_the_skill_as_support_of_features_and_model(path):
    bindings = json.loads(path.read_text(encoding="utf-8"))["bindings"]
    assert "feature-selection" in bindings["features"]["support"]
    assert bindings["features"]["support"][-1] == "notebook-report"
    assert bindings["model"]["support"] == ["feature-selection", "notebook-report"]
    for stage, entry in bindings.items():
        if stage not in ("features", "model"):
            assert "feature-selection" not in entry["support"], stage
        assert entry["nuclear"] != "feature-selection"
