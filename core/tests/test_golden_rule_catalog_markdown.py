"""The golden rule catalog as one markdown file, through the core CLI.

The catalog is project data: one markdown file in the harness configuration
directory, one section per rule (``## <id> (v<version>)``, a ``key: value``
list with force, stage, mechanism and status, and the statement in prose
below). The core finds it by itself, so ``--catalog-path`` is optional, and
carries each effective rule's statement in the stage context.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from mllc_core.cli import main
from mllc_core.errors import ValidationError
from mllc_core.golden_rules import GoldenRuleCatalog, parse_catalog_markdown

CATALOG_FILENAME = "mllc-golden-rules.md"


def _run(capsys, argv):
    exit_code = main(argv)
    captured = capsys.readouterr()
    return exit_code, json.loads(captured.out)


def _section(
    rule_id: str = "keep-a-baseline",
    version: str = "1",
    *,
    fuerza: str | None = "alerta",
    etapa: str | None = "model",
    mecanismo: str | None = "atestacion",
    estado: str | None = "active",
    statement: str = "Compare every candidate against a naive baseline.",
) -> str:
    meta = [
        ("fuerza", fuerza),
        ("etapa", etapa),
        ("mecanismo", mecanismo),
        ("estado", estado),
    ]
    lines = [f"## {rule_id} (v{version})", ""]
    lines += [f"- {key}: {value}" for key, value in meta if value is not None]
    lines += ["", statement, ""]
    return "\n".join(lines)


def _catalog(*sections: str) -> str:
    return "# Golden rules\n\nProject practices.\n\n" + "\n".join(sections)


def _project(tmp_path: Path, capsys, catalog_text: str | None = None):
    root = str(tmp_path / ".mllc")
    _run(capsys, ["--root", root, "initialize"])
    config_dir = tmp_path / "cfg"
    config_dir.mkdir()
    if catalog_text is not None:
        (config_dir / CATALOG_FILENAME).write_text(catalog_text, encoding="utf-8")
    return root, str(config_dir)


def _context(capsys, root, config_dir, stage="model", *extra):
    return _run(
        capsys,
        ["--root", root, "compose-context", "--stage", stage,
         "--config-dir", config_dir, *extra],
    )


# ---------------------------------------------------------------------------
# Detection
# ---------------------------------------------------------------------------
def test_the_catalog_in_the_config_dir_is_found_without_catalog_path(tmp_path, capsys):
    root, cfg = _project(tmp_path, capsys, _catalog(_section()))
    code, out = _context(capsys, root, cfg)
    assert code == 0, out
    rules = out["effective_golden_rules"]
    assert [(r["rule_id"], r["rule_version"]) for r in rules] == [("keep-a-baseline", 1)]
    assert rules[0]["effective_force"] == "alerta"
    assert rules[0]["mechanism"] == "atestacion"
    assert rules[0]["status"] == "active"


def test_no_catalog_in_the_config_dir_means_no_rules(tmp_path, capsys):
    root, cfg = _project(tmp_path, capsys, None)
    code, out = _context(capsys, root, cfg)
    assert code == 0, out
    assert out["effective_golden_rules"] == []


def test_an_explicit_catalog_path_wins_over_the_config_dir(tmp_path, capsys):
    root, cfg = _project(tmp_path, capsys, _catalog(_section("from-config")))
    explicit = tmp_path / "other.md"
    explicit.write_text(_catalog(_section("from-explicit")), encoding="utf-8")
    code, out = _context(capsys, root, cfg, "model", "--catalog-path", str(explicit))
    assert code == 0, out
    assert [r["rule_id"] for r in out["effective_golden_rules"]] == ["from-explicit"]


def test_an_explicit_json_catalog_path_keeps_working(tmp_path, capsys):
    root, cfg = _project(tmp_path, capsys, _catalog(_section("from-config")))
    explicit = tmp_path / "catalog.json"
    explicit.write_text(
        json.dumps(
            [
                {
                    "id": "legacy",
                    "version": 1,
                    "default_force": "alerta",
                    "applicability": {"stage": "model"},
                    "mechanism": "discusion",
                }
            ]
        ),
        encoding="utf-8",
    )
    code, out = _context(capsys, root, cfg, "model", "--catalog-path", str(explicit))
    assert code == 0, out
    assert [r["rule_id"] for r in out["effective_golden_rules"]] == ["legacy"]


def test_evaluate_golden_rule_finds_the_catalog_in_the_config_dir(tmp_path, capsys):
    root, cfg = _project(
        tmp_path, capsys, _catalog(_section(fuerza="bloqueante", estado="active"))
    )
    _, inspect_out = _run(capsys, ["--root", root, "inspect"])
    code, rec = _run(
        capsys,
        ["--root", root, "record-result", "--stage", "intake",
         "--content", "{}", "--expected-last-seq", str(inspect_out["last_seq"])],
    )
    assert code == 0, rec
    _, inspect_out = _run(capsys, ["--root", root, "inspect"])
    code, out = _run(
        capsys,
        ["--root", root, "evaluate-golden-rule", "--config-dir", cfg,
         "--result-id", rec["result_id"], "--rule-id", "keep-a-baseline",
         "--rule-version", "1", "--mechanism", "atestacion", "--outcome", "cumple",
         "--expected-last-seq", str(inspect_out["last_seq"])],
    )
    assert code == 0, out
    assert out["effective_force"] == "bloqueante"


# ---------------------------------------------------------------------------
# Statement in the stage context
# ---------------------------------------------------------------------------
def test_the_context_carries_each_effective_rules_statement(tmp_path, capsys):
    text = _catalog(
        _section("keep-a-baseline", statement="Compare against a naive baseline.\n\nSecond paragraph."),
        _section("other-stage", etapa="deploy", statement="Not for model."),
    )
    root, cfg = _project(tmp_path, capsys, text)
    code, out = _context(capsys, root, cfg, "model")
    assert code == 0, out
    (rule,) = out["effective_golden_rules"]
    assert rule["statement"] == "Compare against a naive baseline.\n\nSecond paragraph."


# ---------------------------------------------------------------------------
# Draft never blocks
# ---------------------------------------------------------------------------
def test_a_draft_rule_resolves_to_sugerencia_whatever_its_force(tmp_path, capsys):
    root, cfg = _project(
        tmp_path, capsys, _catalog(_section(fuerza="bloqueante", estado="draft"))
    )
    code, out = _context(capsys, root, cfg)
    assert code == 0, out
    (rule,) = out["effective_golden_rules"]
    assert rule["effective_force"] == "sugerencia"
    assert rule["status"] == "draft"


# ---------------------------------------------------------------------------
# Rejection of malformed sections, naming the rule
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "section",
    [
        _section("bad-force", fuerza="obligatoria"),
        _section("bad-mechanism", mecanismo="magia"),
        _section("bad-status", estado="beta"),
        _section("bad-version", version="0"),
        _section("bad-stage", etapa="nonsense"),
        _section("no-force", fuerza=None),
        _section("no-stage", etapa=None),
        _section("no-mechanism", mecanismo=None),
        _section("no-status", estado=None),
        _section("no-statement", statement=""),
    ],
)
def test_a_malformed_section_is_rejected_and_names_the_rule(tmp_path, capsys, section):
    rule_id = section.split()[1]
    root, cfg = _project(tmp_path, capsys, _catalog(_section("fine-rule"), section))
    code, out = _context(capsys, root, cfg)
    assert code == 1
    assert out["error"] == "validation_error"
    assert rule_id in out["message"]


def test_a_duplicate_id_and_version_is_rejected(tmp_path, capsys):
    root, cfg = _project(tmp_path, capsys, _catalog(_section("dup"), _section("dup")))
    code, out = _context(capsys, root, cfg)
    assert code == 1
    assert "dup" in out["message"]


# ---------------------------------------------------------------------------
# A newer version replaces the older one in the context
# ---------------------------------------------------------------------------
def _versions(out):
    return [(r["rule_id"], r["rule_version"]) for r in out["effective_golden_rules"]]


def test_the_context_carries_only_the_highest_version_of_a_rule(tmp_path, capsys):
    root, cfg = _project(
        tmp_path,
        capsys,
        _catalog(
            _section("evolving", "1", statement="Old meaning."),
            _section("evolving", "2", statement="New meaning."),
        ),
    )
    code, out = _context(capsys, root, cfg)
    assert code == 0, out
    assert _versions(out) == [("evolving", 2)]
    assert out["effective_golden_rules"][0]["statement"] == "New meaning."


def test_the_highest_version_wins_whatever_the_order_in_the_file(tmp_path, capsys):
    root, cfg = _project(
        tmp_path, capsys, _catalog(_section("evolving", "2"), _section("evolving", "1"))
    )
    code, out = _context(capsys, root, cfg)
    assert code == 0, out
    assert _versions(out) == [("evolving", 2)]


def test_a_draft_newer_version_replaces_an_active_one_and_never_blocks(tmp_path, capsys):
    root, cfg = _project(
        tmp_path,
        capsys,
        _catalog(
            _section("evolving", "1", fuerza="bloqueante", estado="active"),
            _section("evolving", "2", fuerza="bloqueante", estado="draft"),
        ),
    )
    code, out = _context(capsys, root, cfg)
    assert code == 0, out
    (rule,) = out["effective_golden_rules"]
    assert (rule["rule_id"], rule["rule_version"]) == ("evolving", 2)
    assert rule["status"] == "draft"
    assert rule["effective_force"] == "sugerencia"


def test_an_older_version_does_not_resurface_when_the_newer_one_moves_stage(
    tmp_path, capsys
):
    root, cfg = _project(
        tmp_path,
        capsys,
        _catalog(
            _section("evolving", "1", etapa="model"),
            _section("evolving", "2", etapa="deploy"),
        ),
    )
    code, out = _context(capsys, root, cfg, "model")
    assert code == 0, out
    assert out["effective_golden_rules"] == []
    code, out = _context(capsys, root, cfg, "deploy")
    assert code == 0, out
    assert _versions(out) == [("evolving", 2)]


def test_rules_with_different_ids_are_unaffected_by_each_others_versions(
    tmp_path, capsys
):
    root, cfg = _project(
        tmp_path,
        capsys,
        _catalog(_section("a", "1"), _section("a", "2"), _section("b", "1")),
    )
    code, out = _context(capsys, root, cfg)
    assert code == 0, out
    assert _versions(out) == [("a", 2), ("b", 1)]


def test_config_show_lists_every_version_and_config_validate_accepts_them(
    tmp_path, capsys
):
    _, cfg = _project(
        tmp_path, capsys, _catalog(_section("evolving", "1"), _section("evolving", "2"))
    )
    code, shown = _run(capsys, ["config", "show", "--config-dir", cfg])
    assert code == 0, shown
    assert [(r["id"], r["version"]) for r in shown["catalog"]["rules"]] == [
        ("evolving", 1),
        ("evolving", 2),
    ]
    code, checked = _run(capsys, ["config", "validate", "--config-dir", cfg])
    assert code == 0, checked
    assert checked["valid"] is True


def test_an_evaluation_against_an_older_version_keeps_that_versions_force(
    tmp_path, capsys
):
    root, cfg = _project(
        tmp_path,
        capsys,
        _catalog(
            _section("evolving", "1", fuerza="bloqueante", estado="active"),
            _section("evolving", "2", fuerza="alerta", estado="draft"),
        ),
    )
    _, inspect_out = _run(capsys, ["--root", root, "inspect"])
    code, rec = _run(
        capsys,
        ["--root", root, "record-result", "--stage", "intake",
         "--content", "{}", "--expected-last-seq", str(inspect_out["last_seq"])],
    )
    assert code == 0, rec

    def evaluate(version):
        _, state = _run(capsys, ["--root", root, "inspect"])
        return _run(
            capsys,
            ["--root", root, "evaluate-golden-rule", "--config-dir", cfg,
             "--result-id", rec["result_id"], "--rule-id", "evolving",
             "--rule-version", version, "--mechanism", "atestacion",
             "--outcome", "cumple", "--expected-last-seq", str(state["last_seq"])],
        )

    code, old = evaluate("1")
    assert code == 0, old
    assert old["effective_force"] == "bloqueante"
    code, new = evaluate("2")
    assert code == 0, new
    assert new["effective_force"] == "sugerencia"


# ---------------------------------------------------------------------------
# Parser API
# ---------------------------------------------------------------------------
def test_parse_catalog_markdown_returns_the_catalog_with_statements():
    catalog = parse_catalog_markdown(_catalog(_section()))
    (rule,) = catalog.rules
    assert (rule.id, rule.version, rule.default_force) == ("keep-a-baseline", 1, "alerta")
    assert rule.applicability == {"stage": "model"}
    assert rule.statement == "Compare every candidate against a naive baseline."


def test_parse_catalog_markdown_ignores_text_before_the_first_section():
    assert parse_catalog_markdown("# Title\n\nJust an intro.\n").rules == ()


def test_parse_catalog_markdown_error_names_the_rule():
    with pytest.raises(ValidationError) as caught:
        parse_catalog_markdown(_catalog(_section("named-rule", fuerza="x")))
    assert "named-rule" in str(caught.value)
    assert caught.value.details["rule_id"] == "named-rule"


def test_a_header_without_a_version_is_rejected():
    with pytest.raises(ValidationError) as caught:
        parse_catalog_markdown("## lonely-rule\n\n- fuerza: alerta\n")
    assert "lonely-rule" in str(caught.value)


# ---------------------------------------------------------------------------
# Loading with every problem
# ---------------------------------------------------------------------------
def _write(tmp_path: Path, text: str, name: str = CATALOG_FILENAME) -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_load_with_problems_returns_one_problem_per_invalid_section(tmp_path):
    path = _write(
        tmp_path,
        _catalog(
            _section("bad-a", fuerza="muy-fuerte"),
            _section("fine"),
            _section("bad-b", etapa="nowhere"),
        ),
    )

    catalog, problems = GoldenRuleCatalog.load_with_problems(path)

    assert [rule.id for rule in catalog.rules] == ["fine"]
    assert [p.details["rule_id"] for p in problems] == ["bad-a", "bad-b"]
    assert all(isinstance(p, ValidationError) for p in problems)


def test_load_with_problems_flags_the_repeat_and_keeps_the_first_section(tmp_path):
    path = _write(tmp_path, _catalog(_section("dup"), _section("dup")))

    catalog, problems = GoldenRuleCatalog.load_with_problems(path)

    assert [rule.id for rule in catalog.rules] == ["dup"]
    [problem] = problems
    assert problem.details["rule_id"] == "dup"
    assert "more than once" in problem.message


def test_load_with_problems_is_empty_for_a_valid_catalog(tmp_path):
    path = _write(tmp_path, _catalog(_section("one"), _section("two")))

    catalog, problems = GoldenRuleCatalog.load_with_problems(path)

    assert problems == []
    assert len(catalog.rules) == 2


def test_load_with_problems_without_a_path_is_an_empty_catalog():
    catalog, problems = GoldenRuleCatalog.load_with_problems(None)

    assert catalog.rules == () and problems == []


def test_load_with_problems_reports_a_malformed_json_catalog_as_one_problem(tmp_path):
    path = _write(tmp_path, json.dumps({"rules": "nope"}), "catalog.json")

    catalog, problems = GoldenRuleCatalog.load_with_problems(path)

    assert catalog.rules == ()
    assert len(problems) == 1


def test_strict_load_still_fails_on_the_first_invalid_section(tmp_path):
    path = _write(
        tmp_path,
        _catalog(_section("bad-a", fuerza="x"), _section("bad-b", etapa="x")),
    )

    with pytest.raises(ValidationError) as caught:
        GoldenRuleCatalog.load(path)

    assert caught.value.details["rule_id"] == "bad-a"
    assert "bad-b" not in str(caught.value)


# ---------------------------------------------------------------------------
# The seeded reference catalog
# ---------------------------------------------------------------------------
_REFERENCE_CATALOG = Path(__file__).resolve().parents[2] / "adapters" / "golden-rules.md"


def test_the_reference_catalog_is_a_small_draft_set_covering_every_mechanism():
    catalog = parse_catalog_markdown(_REFERENCE_CATALOG.read_text(encoding="utf-8"))
    rules = catalog.rules
    assert 3 <= len(rules) <= 5
    assert {r.status for r in rules} == {"draft"}
    assert {r.mechanism for r in rules} == {"check_determinista", "atestacion", "discusion"}
    assert len({r.applicability["stage"] for r in rules}) >= 3
    for rule in rules:
        assert catalog.resolve_effective_force(rule.id, rule.version)[0] == "sugerencia"


def test_the_reference_catalog_carries_no_development_provenance():
    text = _REFERENCE_CATALOG.read_text(encoding="utf-8")
    for marker in ("ADR", "issue #", "ticket", "#1"):
        assert marker not in text
