"""The project's configuration: show it, validate it, change its binding.

The configuration is data the harness adapter points the core at (see
``harness``): the binding (``mllc-bindings.json``), the golden rule catalog
(``mllc-golden-rules.md``) and the local constitution. It is project data,
not canonical state, so nothing here reads or writes the journal.

- ``show`` reports what is in force.
- ``validate`` checks the binding's shape, that every skill it names exists
  in the harness's skills directory, and that the catalog parses. It
  collects every problem it finds rather than stopping at the first.
- ``set_binding`` changes one stage's binding, after checking the skills
  exist, and writes nothing when the check fails.

The prose parts of the configuration (catalog rules, local constitution) are
edited by the agent with the Data Scientist, followed by ``validate``.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from mllc_core.bindings import DEFAULT_BINDINGS, BindingCatalog, is_name_list
from mllc_core.errors import ValidationError
from mllc_core.golden_rules import GoldenRuleCatalog
from mllc_core.harness import BINDINGS_FILENAME, HarnessPaths
from mllc_core.schema import STAGES

_ROLE_NUCLEAR = "nuclear"
_ROLE_SUPPORT = "support"


def _rule_to_dict(rule: Any) -> dict[str, Any]:
    return {
        "id": rule.id,
        "version": rule.version,
        "default_force": rule.default_force,
        "mechanism": rule.mechanism,
        "status": rule.status,
        "applicability": dict(rule.applicability),
        "statement": rule.statement,
    }


def show(harness: HarnessPaths) -> dict[str, Any]:
    """The effective configuration: binding, golden rule catalog, constitution."""
    binding_file = harness.binding_config_file()
    bindings = BindingCatalog.load(binding_file)
    catalog_file = harness.catalog_file()
    catalog = GoldenRuleCatalog.load(catalog_file)
    constitution = harness.constitution_file
    return {
        "binding": {
            "path": None if binding_file is None else str(binding_file),
            "stages": {
                stage: binding.to_dict()
                for stage, binding in bindings.bindings.items()
            },
        },
        "catalog": {
            "path": None if catalog_file is None else str(catalog_file),
            "rules": [_rule_to_dict(rule) for rule in catalog.rules],
        },
        "constitution": {
            "path": None if constitution is None else str(constitution),
            "exists": constitution is not None and Path(constitution).is_file(),
        },
    }


def _shape_problems(mapping: dict[str, Any]) -> list[dict[str, Any]]:
    """Every problem with the stages and entries of a binding mapping."""
    problems: list[dict[str, Any]] = []
    for stage, entry in mapping.items():
        if stage not in STAGES:
            problems.append(
                {
                    "area": "binding",
                    "stage": stage,
                    "message": f"binding names stage {stage!r}, which the "
                    f"pipeline does not have (stages: {', '.join(STAGES)})",
                }
            )
            continue
        problems += [
            {"area": "binding", "stage": stage, "message": message}
            for message in BindingCatalog.entry_problems(stage, entry)
        ]
    return problems


def _missing_skill_problems(
    catalog: BindingCatalog, harness: HarnessPaths
) -> list[dict[str, Any]]:
    problems: list[dict[str, Any]] = []
    for stage, binding in catalog.bindings.items():
        roles = [(binding.nuclear, _ROLE_NUCLEAR)] + [
            (skill, _ROLE_SUPPORT) for skill in binding.support
        ]
        for skill, role in roles:
            if not harness.skill_exists(skill):
                problems.append(
                    {
                        "area": "skills",
                        "stage": stage,
                        "skill": skill,
                        "role": role,
                        "message": f"stage {stage!r} binds {role} skill "
                        f"{skill!r}, which does not exist in the skills "
                        f"directory {harness.skills_dir}",
                    }
                )
    return problems


def validate(harness: HarnessPaths) -> dict[str, Any]:
    """Check the whole configuration; raise ``ValidationError`` listing every problem.

    Skills are checked only when the harness passed its skills directory;
    the result says whether they were.
    """
    problems: list[dict[str, Any]] = []
    skills_checked = harness.skills_dir is not None

    catalog = None
    try:
        mapping = BindingCatalog.read_mapping(harness.binding_config_file())
    except ValidationError as exc:
        problems.append({"area": "binding", "message": exc.message})
    else:
        problems += _shape_problems(mapping)
        catalog = BindingCatalog.from_mapping(
            {
                stage: entry
                for stage, entry in mapping.items()
                if not BindingCatalog.entry_problems(stage, entry)
            }
        )
    if catalog is not None and skills_checked:
        problems += _missing_skill_problems(catalog, harness)

    rules, catalog_problems = GoldenRuleCatalog.load_with_problems(harness.catalog_file())
    for exc in catalog_problems:
        problem = {"area": "catalog", "message": exc.message}
        if "rule_id" in exc.details:
            problem["rule_id"] = exc.details["rule_id"]
        problems.append(problem)

    if problems:
        raise ValidationError(
            "configuration is not valid: "
            + "; ".join(problem["message"] for problem in problems),
            problems=problems,
        )
    return {
        "valid": True,
        "skills_checked": skills_checked,
        "stages": sorted(catalog.bindings),
        "rules": len(rules.rules),
    }


def _format_binding_file(mapping: dict[str, Any]) -> str:
    """Render ``{"bindings": mapping}`` with short lists on one line."""
    lines = ["{", '  "bindings": {']
    stages = list(mapping)
    for s_index, stage in enumerate(stages):
        entry = mapping[stage]
        lines.append(f"    {json.dumps(stage)}: {{")
        keys = list(entry)
        for k_index, key in enumerate(keys):
            comma = "," if k_index < len(keys) - 1 else ""
            lines.append(f"      {json.dumps(key)}: {json.dumps(entry[key])}{comma}")
        lines.append("    }" + ("," if s_index < len(stages) - 1 else ""))
    lines += ["  }", "}", ""]
    return "\n".join(lines)


def _string_list(value: Any, what: str) -> list[str]:
    if not is_name_list(value):
        raise ValidationError(f"{what} must be a JSON array of names", what=what)
    return list(value)


def set_binding(
    harness: HarnessPaths,
    stage: str,
    nuclear: str,
    *,
    support: Any = None,
    capabilities: Any = None,
) -> dict[str, Any]:
    """Change ``stage``'s binding in the project's binding file.

    ``support`` and ``capabilities`` keep their current values when omitted.
    Every named skill must exist in the harness's skills directory; when one
    does not, nothing is written. A project without a binding file gets one
    seeded from the reference bindings with this change applied.
    """
    if stage not in STAGES:
        raise ValidationError(
            f"stage {stage!r} is not a pipeline stage (stages: {', '.join(STAGES)})",
            stage=stage,
        )
    if harness.config_dir is None:
        raise ValidationError(
            "set-binding needs the harness configuration directory to write the "
            "binding to (--config-dir)"
        )
    if harness.skills_dir is None:
        raise ValidationError(
            "set-binding needs the harness skills directory to check that the "
            "skills exist (--skills-dir)"
        )

    binding_file = harness.binding_config_file()
    mapping = BindingCatalog.read_mapping(binding_file)
    previous = mapping.get(stage)
    base = previous or DEFAULT_BINDINGS.get(stage, {})
    entry = {
        "capabilities": (
            list(base.get("capabilities", []))
            if capabilities is None
            else _string_list(capabilities, "capabilities")
        ),
        "nuclear": nuclear,
        "support": (
            list(base.get("support", []))
            if support is None
            else _string_list(support, "support")
        ),
    }

    problems = []
    for skill, role in [(nuclear, _ROLE_NUCLEAR)] + [
        (s, _ROLE_SUPPORT) for s in entry["support"]
    ]:
        if not harness.skill_exists(skill):
            problems.append(
                {
                    "area": "skills",
                    "stage": stage,
                    "skill": skill,
                    "role": role,
                    "message": f"stage {stage!r} cannot bind {role} skill "
                    f"{skill!r}: it does not exist in the skills directory "
                    f"{harness.skills_dir}",
                }
            )
    if problems:
        raise ValidationError(
            "binding not changed: " + "; ".join(p["message"] for p in problems),
            problems=problems,
        )

    mapping[stage] = entry
    target = Path(harness.config_dir) / BINDINGS_FILENAME
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".tmp")
    temporary.write_text(_format_binding_file(mapping), encoding="utf-8")
    os.replace(temporary, target)
    return {
        "stage": stage,
        "binding": BindingCatalog.load(target).resolve(stage).to_dict(),
        "previous": None if previous is None else BindingCatalog.from_mapping(
            {stage: previous}
        ).resolve(stage).to_dict(),
        "path": str(target),
    }
