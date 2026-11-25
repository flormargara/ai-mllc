"""Materialize the MLLC delivery surface into a project's Claude Code layout.

MLLC is agnostic of the harness; each harness adapter renders the same
delivery surface into that harness's own native primitives. On Claude Code
the native primitives live under ``<project>/.claude/``:

* **Skills** under ``.claude/skills/<name>/SKILL.md`` — each skill is a folder
  with a ``SKILL.md`` whose frontmatter ``name`` makes it invocable as
  ``/<name>``. The surface's logical tokens render here: the ``/mllc`` router,
  the seven ``/mllc-*`` stage tokens and the ``/mllc-config`` support token,
  plus the shared ``mllc-metacontract`` and ``mllc-operations`` the stage
  skills lean on. The **nuclear skills** that carry each stage's scientific
  work render here too, read from the repo's shared skills source.
* **Rules** under ``.claude/rules/*.md`` — Claude Code loads every markdown
  file there into context at the start of each session, so a rule without
  ``paths`` frontmatter is always on. The effective constitution's base layer
  and the agent persona render here.

This module owns that materialization for the Claude Code adapter:

* It renders the surface's **skills** and the **nuclear skills** into
  ``.claude/skills/``.
* It renders the framework-owned **rules** — the base constitution and the
  agent persona — into ``.claude/rules/``.
* It seeds the project-owned **binding configuration** at
  ``.claude/mllc-bindings.json``, the **golden rule catalog** at
  ``.claude/mllc-golden-rules.md`` and the **local constitution** at
  ``.claude/rules/mllc-constitution-local.md``. All three are project-owned:
  seeded once and never clobbered, so an edit survives re-provisioning.
* It writes the **version stamp** at ``.claude/mllc-version`` — the installed
  MLLC version and nothing else, rewritten on every run, which the ``/mllc``
  router compares with the core's version.

The rendered surface reaches the deterministic core through the
harness-agnostic ``mllc-core`` CLI; this adapter imports nothing from the
core. Materialization is file copying.
"""

from __future__ import annotations

import argparse
from importlib.metadata import version as _installed_version
import shutil
import sys
from pathlib import Path

CLAUDE_DIR = ".claude"
CLAUDE_SKILLS_DIR = f"{CLAUDE_DIR}/skills"
CLAUDE_RULES_DIR = f"{CLAUDE_DIR}/rules"

SKILL_MANIFEST = "SKILL.md"
RULE_SUFFIX = ".md"

LOCAL_BINDINGS_FILENAME = "mllc-bindings.json"
CLAUDE_BINDINGS_PATH = f"{CLAUDE_DIR}/{LOCAL_BINDINGS_FILENAME}"

LOCAL_GOLDEN_RULES_FILENAME = "mllc-golden-rules.md"
CLAUDE_GOLDEN_RULES_PATH = f"{CLAUDE_DIR}/{LOCAL_GOLDEN_RULES_FILENAME}"
GOLDEN_RULES_SOURCE_FILENAME = "golden-rules.md"

LOCAL_CONSTITUTION_FILENAME = "mllc-constitution-local.md"
CLAUDE_LOCAL_CONSTITUTION_PATH = f"{CLAUDE_RULES_DIR}/{LOCAL_CONSTITUTION_FILENAME}"
LOCAL_CONSTITUTION_TEMPLATE = "local-constitution-template.md"

VERSION_STAMP_FILENAME = "mllc-version"
CLAUDE_VERSION_STAMP_PATH = f"{CLAUDE_DIR}/{VERSION_STAMP_FILENAME}"

PACKAGE_NAME = "mllc-claude"


def _files_with_suffix(source_dir: Path, suffix: str) -> list[Path]:
    """The files directly under ``source_dir`` with ``suffix``, sorted."""
    if not source_dir.is_dir():
        return []
    return sorted(
        child
        for child in source_dir.iterdir()
        if child.is_file() and child.suffix == suffix
    )


def _skill_dirs(source_skills_dir: Path) -> list[Path]:
    """The skill folders under ``source_skills_dir`` (each has a SKILL.md)."""
    if not source_skills_dir.is_dir():
        return []
    return sorted(
        child
        for child in source_skills_dir.iterdir()
        if child.is_dir() and (child / SKILL_MANIFEST).is_file()
    )


def provision_skills(source_skills_dir: Path, target_root: Path) -> list[str]:
    """Copy every skill under ``source_skills_dir`` into ``.claude/skills/``.

    A previously provisioned copy is replaced, so a re-run refreshes the
    skills to the current version. Skills in the project that this source
    does not ship are left alone. Returns the provisioned names, sorted.
    """
    target_skills_dir = Path(target_root) / CLAUDE_SKILLS_DIR
    target_skills_dir.mkdir(parents=True, exist_ok=True)

    provisioned: list[str] = []
    for skill_dir in _skill_dirs(Path(source_skills_dir)):
        skill_target = target_skills_dir / skill_dir.name
        if skill_target.is_symlink() or skill_target.is_file():
            skill_target.unlink()
        elif skill_target.exists():
            shutil.rmtree(skill_target)
        shutil.copytree(skill_dir, skill_target)
        provisioned.append(skill_dir.name)
    return sorted(provisioned)


def provision_rules(source_rules_dir: Path, target_root: Path) -> list[str]:
    """Copy the framework-owned rules into ``.claude/rules/``.

    These are the always-on layers: the base constitution and the agent
    persona. The project-owned local constitution is seeded separately.
    Overwrites a previously rendered copy. Returns the rule names, sorted.
    """
    target_dir = Path(target_root) / CLAUDE_RULES_DIR
    target_dir.mkdir(parents=True, exist_ok=True)

    rendered: list[str] = []
    for source_file in _files_with_suffix(Path(source_rules_dir), RULE_SUFFIX):
        shutil.copyfile(source_file, target_dir / source_file.name)
        rendered.append(source_file.stem)
    return sorted(rendered)


def _seed(source_file: Path, destination: Path, overwrite: bool) -> tuple[Path, bool]:
    """Copy ``source_file`` to ``destination`` only when absent (or forced)."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() and not overwrite:
        return destination, False
    shutil.copyfile(source_file, destination)
    return destination, True


def provision_binding_config(
    source_bindings_file: Path, target_root: Path, *, overwrite: bool = False
) -> tuple[Path, bool]:
    """Seed ``.claude/mllc-bindings.json`` from the reference bindings."""
    return _seed(
        Path(source_bindings_file), Path(target_root) / CLAUDE_BINDINGS_PATH, overwrite
    )


def provision_golden_rule_catalog(
    source_catalog_file: Path, target_root: Path, *, overwrite: bool = False
) -> tuple[Path, bool]:
    """Seed ``.claude/mllc-golden-rules.md`` from the reference catalog."""
    return _seed(
        Path(source_catalog_file), Path(target_root) / CLAUDE_GOLDEN_RULES_PATH, overwrite
    )


def provision_local_constitution(
    source_template_file: Path, target_root: Path, *, overwrite: bool = False
) -> tuple[Path, bool]:
    """Seed ``.claude/rules/mllc-constitution-local.md`` from the template."""
    return _seed(
        Path(source_template_file),
        Path(target_root) / CLAUDE_LOCAL_CONSTITUTION_PATH,
        overwrite,
    )


def provision_version_stamp(target_root: Path, version: str | None = None) -> Path:
    """Write the installed MLLC version to ``.claude/mllc-version``."""
    if version is None:
        version = _installed_version(PACKAGE_NAME)
    destination = Path(target_root) / CLAUDE_VERSION_STAMP_PATH
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(f"{version}\n", encoding="utf-8")
    return destination


def provisioned_skills(target_root: Path) -> list[str]:
    """The skill names already materialized in the project, sorted."""
    return [d.name for d in _skill_dirs(Path(target_root) / CLAUDE_SKILLS_DIR)]


def provisioned_rules(target_root: Path) -> list[str]:
    """The rule names already rendered in the project, sorted."""
    return sorted(
        p.stem
        for p in _files_with_suffix(Path(target_root) / CLAUDE_RULES_DIR, RULE_SUFFIX)
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mllc-claude-provision",
        description="Render the MLLC delivery surface into a project's "
        "Claude Code locations (.claude/skills and .claude/rules) and seed the "
        "project-owned configuration.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"{PACKAGE_NAME} {_installed_version(PACKAGE_NAME)}",
    )
    parser.add_argument(
        "--source",
        required=True,
        help="the adapter's Claude directory (contains skills/, rules/, "
        "bindings.json, and the local constitution template)",
    )
    parser.add_argument(
        "--shared-skills",
        default=None,
        help="the repo's shared nuclear-skills source (default: the "
        "'skills/' directory two levels up from --source)",
    )
    parser.add_argument(
        "--target",
        default=".",
        help="the target project root (default: current directory)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    source = Path(args.source)
    target = Path(args.target)
    shared = (
        Path(args.shared_skills)
        if args.shared_skills is not None
        else source.resolve().parents[1] / "skills"
    )

    skills = sorted(
        provision_skills(shared, target) + provision_skills(source / "skills", target)
    )
    print(
        f"Provisioned {len(skills)} skill(s) into {target}/{CLAUDE_SKILLS_DIR}: "
        f"{', '.join('/' + s for s in skills) if skills else '(none)'}"
    )

    rules = provision_rules(source / "rules", target)
    print(
        f"Rendered {len(rules)} rule(s) into {target}/{CLAUDE_RULES_DIR}: "
        f"{', '.join(rules) if rules else '(none)'}"
    )

    seeds = [
        (source / "bindings.json", provision_binding_config, "binding configuration"),
        (
            source.resolve().parent / GOLDEN_RULES_SOURCE_FILENAME,
            provision_golden_rule_catalog,
            "golden rule catalog",
        ),
        (
            source / LOCAL_CONSTITUTION_TEMPLATE,
            provision_local_constitution,
            "local constitution",
        ),
    ]
    for source_file, seed, label in seeds:
        if not source_file.is_file():
            continue
        path, written = seed(source_file, target)
        print(
            f"Seeded the {label} at {path}."
            if written
            else f"Kept the existing {label} at {path}."
        )

    stamp = provision_version_stamp(target)
    print(
        f"Installed MLLC version {stamp.read_text(encoding='utf-8').strip()}, "
        f"recorded at {stamp}."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
