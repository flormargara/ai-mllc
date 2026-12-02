"""Materialize the MLLC delivery surface into a project's Copilot-native layout.

MLLC is agnostic of the harness; each harness adapter renders the same
delivery surface into that harness's own native primitives. On Copilot the
native primitives live under ``<project>/.github/``:

* **Agent Skills** under ``.github/skills/<name>/SKILL.md`` — each skill is a
  folder with a ``SKILL.md`` whose frontmatter ``name`` makes it invocable as
  ``/<name>``. The surface's commands render here: the ``/mllc`` router and
  the six ``/mllc-*`` stage tokens and the ``/mllc-config`` and
  ``/mllc-discovery`` support tokens, plus the shared ``mllc-metacontract`` and
  ``mllc-operations`` the stage skills lean on. The skills the binding
  configuration names — nuclear and support alike — and the shared skills
  the support tokens run through come from the repo's shared skills source
  and render beside them.
* **custom instructions** under ``.github/instructions/*.instructions.md`` —
  each file carries an ``applyTo`` frontmatter that decides when Copilot
  attaches it. The effective constitution's base layer and the agent persona
  render here as always-on instructions (``applyTo: '**'``).

This module owns that materialization for the Copilot adapter and is the
single authority the bootstrap and the activation smoke both call:

* It renders the surface's **skills** into ``.github/skills/``, plus every
  shared skill the adapter's binding configuration names and every shared
  skill a support token runs through. The deploy stage is
  not part of this surface, so a skill only that stage binds is not rendered.
* It renders the framework-owned **instructions** — the base constitution and
  the agent persona — into ``.github/instructions/``.
* It seeds the project-owned **binding configuration** at
  ``.github/mllc-bindings.json``, the **golden rule catalog** at
  ``.github/mllc-golden-rules.md`` and the project-owned **local constitution**
  at ``.github/instructions/mllc-constitution-local.instructions.md``. Both
  are project-owned: seeded once and never clobbered, so an edit survives
  re-provisioning.

The rendered surface reaches the deterministic core through the
harness-agnostic ``mllc-core`` CLI; this adapter ships no behavioral wrapper
and imports nothing from the core. Materialization is pure file copying.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from collections.abc import Collection
from pathlib import Path

# Where the Copilot harness expects each kind of resource, relative to a
# project root. A skill is a folder with a SKILL.md invocable as /<name>; an
# instruction is a *.instructions.md file whose applyTo frontmatter decides
# when it attaches.
COPILOT_SKILLS_DIR = ".github/skills"
COPILOT_INSTRUCTIONS_DIR = ".github/instructions"

SKILL_MANIFEST = "SKILL.md"
INSTRUCTION_SUFFIX = ".instructions.md"

# The project-owned binding configuration, seeded from the adapter's
# reference defaults and never overwritten once present. The rendered
# surface reads it to resolve which skill carries each stage's work.
LOCAL_BINDINGS_FILENAME = "mllc-bindings.json"
COPILOT_BINDINGS_PATH = f".github/{LOCAL_BINDINGS_FILENAME}"

# The project-owned golden rule catalog: one markdown file seeded from the
# reference catalog shared by every adapter, never overwritten once present.
# The core finds it in the configuration directory by this name.
LOCAL_GOLDEN_RULES_FILENAME = "mllc-golden-rules.md"
COPILOT_GOLDEN_RULES_PATH = f".github/{LOCAL_GOLDEN_RULES_FILENAME}"
GOLDEN_RULES_SOURCE_FILENAME = "golden-rules.md"

# The project-owned local constitution, rendered as a Copilot instruction.
# It is the local layer of the effective constitution; the base layer is a
# framework-owned instruction that re-provisioning refreshes.
LOCAL_CONSTITUTION_FILENAME = f"mllc-constitution-local{INSTRUCTION_SUFFIX}"
COPILOT_LOCAL_CONSTITUTION_PATH = (
    f"{COPILOT_INSTRUCTIONS_DIR}/{LOCAL_CONSTITUTION_FILENAME}"
)


# Shared skills a support token runs through. No stage binds them, so the
# binding configuration does not name them, but the token needs them in the
# project: /mllc-discovery runs its work through discover-initiative.
SUPPORT_TOKEN_SKILLS = ("discover-initiative",)


def _skill_dirs(source_skills_dir: Path) -> list[Path]:
    """The skill folders under ``source_skills_dir`` (each has a SKILL.md)."""
    if not source_skills_dir.is_dir():
        return []
    return sorted(
        child
        for child in source_skills_dir.iterdir()
        if child.is_dir() and (child / SKILL_MANIFEST).is_file()
    )


def _instruction_files(source_dir: Path) -> list[Path]:
    """The ``*.instructions.md`` files directly under ``source_dir``, sorted."""
    if not source_dir.is_dir():
        return []
    return sorted(
        child
        for child in source_dir.iterdir()
        if child.is_file() and child.name.endswith(INSTRUCTION_SUFFIX)
    )


def _instruction_name(path: Path) -> str:
    """The logical name of an instruction file (its name without the suffix)."""
    return path.name[: -len(INSTRUCTION_SUFFIX)]


def bound_skill_names(bindings_file: Path) -> list[str]:
    """The skills a binding configuration names, nuclear and support, sorted."""
    raw = json.loads(Path(bindings_file).read_text(encoding="utf-8"))
    names = {
        skill
        for entry in raw["bindings"].values()
        for skill in [entry["nuclear"], *entry.get("support", [])]
    }
    return sorted(names)


def provision_skills(
    source_skills_dir: Path,
    target_root: Path,
    only: Collection[str] | None = None,
) -> list[str]:
    """Materialize the skills under ``source_skills_dir`` into the project.

    With ``only``, just the named skills are materialized.

    Copies each skill folder into ``<target_root>/.github/skills/<name>/``,
    overwriting a previously provisioned copy so a re-run refreshes the
    skills to the current version. Each ``<name>/SKILL.md`` becomes invocable
    as ``/<name>`` in Copilot. Returns the provisioned skill names, sorted. A
    skill that already exists in the project is refreshed, not duplicated.
    """
    source_skills_dir = Path(source_skills_dir)
    target_skills_dir = Path(target_root) / COPILOT_SKILLS_DIR
    target_skills_dir.mkdir(parents=True, exist_ok=True)

    provisioned: list[str] = []
    for skill_dir in _skill_dirs(source_skills_dir):
        if only is not None and skill_dir.name not in only:
            continue
        destination = target_skills_dir / skill_dir.name
        if destination.exists():
            shutil.rmtree(destination)
        shutil.copytree(skill_dir, destination)
        provisioned.append(skill_dir.name)
    return sorted(provisioned)


def provision_instructions(
    source_instructions_dir: Path, target_root: Path
) -> list[str]:
    """Render every framework-owned instruction into ``.github/instructions/``.

    These are the always-on layers: the base constitution and the agent
    persona, each carrying an ``applyTo`` frontmatter so Copilot attaches it.
    The project-owned local constitution is seeded separately and is not among
    these — the source instructions directory holds only the files a re-run
    may safely refresh. Overwrites a previously rendered copy. Returns the
    rendered instruction names (without the ``.instructions.md`` suffix),
    sorted.
    """
    source_instructions_dir = Path(source_instructions_dir)
    target_dir = Path(target_root) / COPILOT_INSTRUCTIONS_DIR
    target_dir.mkdir(parents=True, exist_ok=True)

    rendered: list[str] = []
    for source_file in _instruction_files(source_instructions_dir):
        shutil.copyfile(source_file, target_dir / source_file.name)
        rendered.append(_instruction_name(source_file))
    return sorted(rendered)


def provision_binding_config(
    source_bindings_file: Path,
    target_root: Path,
    *,
    overwrite: bool = False,
) -> tuple[Path, bool]:
    """Seed the project's binding configuration from the reference defaults.

    Copies ``source_bindings_file`` to
    ``<target_root>/.github/mllc-bindings.json``. The binding configuration is
    project-owned: by default it is seeded only when absent, so a Data
    Scientist's override is never clobbered by a re-run. Returns the target
    path and whether it was written this call.
    """
    source_bindings_file = Path(source_bindings_file)
    destination = Path(target_root) / COPILOT_BINDINGS_PATH
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() and not overwrite:
        return destination, False
    shutil.copyfile(source_bindings_file, destination)
    return destination, True


def provision_golden_rule_catalog(
    source_catalog_file: Path,
    target_root: Path,
    *,
    overwrite: bool = False,
) -> tuple[Path, bool]:
    """Seed the project's golden rule catalog from the reference catalog.

    Copies ``source_catalog_file`` to
    ``<target_root>/.github/mllc-golden-rules.md``. The catalog is
    project-owned: by default it is seeded only when absent, so the Data
    Scientist's edits are never clobbered by a re-run. Returns the target
    path and whether it was written this call.
    """
    source_catalog_file = Path(source_catalog_file)
    destination = Path(target_root) / COPILOT_GOLDEN_RULES_PATH
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() and not overwrite:
        return destination, False
    shutil.copyfile(source_catalog_file, destination)
    return destination, True


def provision_local_constitution(
    source_template_file: Path,
    target_root: Path,
    *,
    overwrite: bool = False,
) -> tuple[Path, bool]:
    """Seed the project's local constitution instruction from the template.

    Copies ``source_template_file`` to
    ``<target_root>/.github/instructions/mllc-constitution-local.instructions.md``.
    Like the binding configuration, the local constitution is project-owned:
    seeded only when absent so a re-run never clobbers the project's edits.
    Returns the target path and whether it was written this call.
    """
    source_template_file = Path(source_template_file)
    destination = Path(target_root) / COPILOT_LOCAL_CONSTITUTION_PATH
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() and not overwrite:
        return destination, False
    shutil.copyfile(source_template_file, destination)
    return destination, True


def provisioned_skills(target_root: Path) -> list[str]:
    """The skill names already materialized in the project, sorted."""
    return [d.name for d in _skill_dirs(Path(target_root) / COPILOT_SKILLS_DIR)]


def provisioned_instructions(target_root: Path) -> list[str]:
    """The instruction names already rendered in the project, sorted."""
    return sorted(
        _instruction_name(p)
        for p in _instruction_files(Path(target_root) / COPILOT_INSTRUCTIONS_DIR)
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mllc-copilot-provision",
        description="Render the MLLC delivery surface into a project's "
        "Copilot-native locations (.github/skills and .github/instructions) "
        "and seed the project-owned binding configuration and local "
        "constitution.",
    )
    parser.add_argument(
        "--source",
        required=True,
        help="the adapter's Copilot directory (contains skills/, "
        "instructions/, bindings.json, and the local constitution template)",
    )
    parser.add_argument(
        "--shared-skills",
        default=None,
        help="the repo's shared skills source (default: the 'skills/' "
        "directory two levels up from --source)",
    )
    parser.add_argument(
        "--target",
        default=".",
        help="the target project root (default: current directory)",
    )
    return parser


def _shared_skills_dir(source: Path, shared_skills: str | None) -> Path:
    """Resolve the shared skills source.

    Defaults to the repo's top-level ``skills/`` directory, found two levels
    up from the adapter's ``--source`` (``<repo>/adapters/copilot`` ->
    ``<repo>/skills``), so the activation smoke resolves it without the flag.
    """
    if shared_skills is not None:
        return Path(shared_skills)
    return source.resolve().parents[1] / "skills"


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    source = Path(args.source)
    target = Path(args.target)

    bindings_source = source / "bindings.json"
    bound = bound_skill_names(bindings_source) if bindings_source.is_file() else []
    skills = provision_skills(
        _shared_skills_dir(source, args.shared_skills),
        target,
        only={*bound, *SUPPORT_TOKEN_SKILLS},
    )
    skills += provision_skills(source / "skills", target)
    skills = sorted(skills)
    print(
        f"Provisioned {len(skills)} skill(s) into {target}/{COPILOT_SKILLS_DIR}: "
        f"{', '.join('/' + s for s in skills) if skills else '(none)'}"
    )

    instructions = provision_instructions(source / "instructions", target)
    print(
        f"Rendered {len(instructions)} instruction(s) into "
        f"{target}/{COPILOT_INSTRUCTIONS_DIR}: "
        f"{', '.join(instructions) if instructions else '(none)'}"
    )

    if bindings_source.is_file():
        path, written = provision_binding_config(bindings_source, target)
        print(
            f"Seeded the binding configuration at {path}."
            if written
            else f"Kept the existing binding configuration at {path}."
        )

    catalog_source = source.resolve().parent / GOLDEN_RULES_SOURCE_FILENAME
    if catalog_source.is_file():
        path, written = provision_golden_rule_catalog(catalog_source, target)
        print(
            f"Seeded the reference golden rule catalog at {path}."
            if written
            else f"Kept the existing golden rule catalog at {path}."
        )

    template = source / f"local-constitution-template{INSTRUCTION_SUFFIX}"
    if template.is_file():
        path, written = provision_local_constitution(template, target)
        print(
            f"Seeded a local constitution stub at {path} — fill it in for "
            "this project."
            if written
            else f"Kept the existing local constitution at {path}."
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
