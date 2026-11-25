"""Materialize the MLLC delivery surface into a project's Cursor-native layout.

MLLC is agnostic of the harness; each harness adapter renders the same
delivery surface into that harness's own native primitives. On Cursor the
native primitives live under ``<project>/.cursor/``:

* **Agent Skills** under ``.cursor/skills/<name>/SKILL.md`` — each skill is a
  folder with a ``SKILL.md`` whose frontmatter ``name`` makes it invocable as
  ``/<name>``. The surface's logical tokens render here: the ``/mllc`` router,
  the seven ``/mllc-*`` stage tokens, and the ``/mllc-issue`` support token,
  plus the shared ``mllc-metacontract``
  and ``mllc-operations`` the stage skills lean on. The **nuclear skills** that
  carry each stage's scientific work render here too — the same set Kiro
  provisions — read from the repo's shared skills source.
* **rules** under ``.cursor/rules/*.mdc`` — each ``.mdc`` carries frontmatter
  that decides when Cursor attaches it. The effective constitution's base
  layer and the agent persona render here as always-on rules
  (``alwaysApply: true``).

This module owns that materialization for the Cursor adapter and is the
single authority the bootstrap and the activation smoke both call:

* It renders the surface's **skills** and the **nuclear skills** into
  ``.cursor/skills/``.
* It renders the framework-owned **rules** — the base constitution and the
  agent persona — into ``.cursor/rules/``.
* It seeds the project-owned **binding configuration** at
  ``.cursor/mllc-bindings.json``, the **golden rule catalog** at
  ``.cursor/mllc-golden-rules.md`` and the project-owned **local constitution**
  at ``.cursor/rules/mllc-constitution-local.mdc``. Both are project-owned:
  seeded once and never clobbered, so an edit survives re-provisioning.
* It writes the **version stamp** at ``.cursor/mllc-version`` — the installed
  MLLC version and nothing else, rewritten on every run, which the ``/mllc``
  router compares with the core's version.
* It reads the **report destination** from the file shared by every adapter
  (``<repo>/adapters/issue-destination.json`` and the issue form it names)
  and renders it into the ``/mllc-issue`` skill; the destination is never
  seeded as project configuration.

The rendered surface reaches the deterministic core through the
harness-agnostic ``mllc-core`` CLI; this adapter ships no behavioral wrapper
and imports nothing from the core. Materialization is file copying, plus filling
the report-destination placeholders in the surface skills.
"""

from __future__ import annotations

import argparse
from collections.abc import Mapping
from dataclasses import dataclass
from importlib.metadata import version as _installed_version
import json
import shutil
import sys
from pathlib import Path

# Where the Cursor harness expects skills and rules, relative to a project
# root. A skill is a folder with a SKILL.md invocable as /<name>; a rule is
# an .mdc file whose frontmatter decides when it attaches.
CURSOR_SKILLS_DIR = ".cursor/skills"
CURSOR_RULES_DIR = ".cursor/rules"

SKILL_MANIFEST = "SKILL.md"
RULE_SUFFIX = ".mdc"

# The project-owned binding configuration, seeded from the adapter's
# reference defaults and never overwritten once present. The rendered
# surface reads it to resolve which skill carries each stage's work.
LOCAL_BINDINGS_FILENAME = "mllc-bindings.json"
CURSOR_BINDINGS_PATH = f".cursor/{LOCAL_BINDINGS_FILENAME}"

# The project-owned golden rule catalog: one markdown file seeded from the
# reference catalog shared by every adapter, never overwritten once present.
# The core finds it in the configuration directory by this name.
LOCAL_GOLDEN_RULES_FILENAME = "mllc-golden-rules.md"
CURSOR_GOLDEN_RULES_PATH = f".cursor/{LOCAL_GOLDEN_RULES_FILENAME}"
GOLDEN_RULES_SOURCE_FILENAME = "golden-rules.md"

# The project-owned local constitution, rendered as a Cursor rule. It is
# the local layer of the effective constitution; the base layer is a
# framework-owned rule that re-provisioning refreshes.
LOCAL_CONSTITUTION_FILENAME = "mllc-constitution-local.mdc"
CURSOR_LOCAL_CONSTITUTION_PATH = f"{CURSOR_RULES_DIR}/{LOCAL_CONSTITUTION_FILENAME}"

# The version stamp: the MLLC version the surface was rendered from, as a bare
# number. The /mllc router compares it with the core's version to notice a
# surface that has fallen behind. Framework-owned: every provisioning run
# rewrites it.
VERSION_STAMP_FILENAME = "mllc-version"
CURSOR_VERSION_STAMP_PATH = f".cursor/{VERSION_STAMP_FILENAME}"

# Where a report about MLLC goes. Defined once for every harness adapter in
# ``<repo>/adapters/issue-destination.json`` (the destination repository and
# the repo-relative path of the issue form the report follows); the form
# supplies the labels. Provisioning renders these values into the skill
# placeholders below, so the /mllc-issue support token carries them and no
# adapter file repeats them.
REPORT_DESTINATION_FILENAME = "issue-destination.json"
REPORT_PLACEHOLDERS = {
    "report_repo": "{{report_repo}}",
    "report_form": "{{report_form}}",
    "report_labels": "{{report_labels}}",
}


@dataclass(frozen=True)
class ReportDestination:
    """Where /mllc-issue publishes: the repo, the form file, its labels."""

    repo: str
    form: str
    labels: tuple[str, ...]

    def placeholder_values(self) -> dict[str, str]:
        """The skill placeholder -> rendered value for this destination."""
        return {
            REPORT_PLACEHOLDERS["report_repo"]: self.repo,
            REPORT_PLACEHOLDERS["report_form"]: self.form,
            REPORT_PLACEHOLDERS["report_labels"]: ",".join(self.labels),
        }


def _form_labels(form_text: str) -> tuple[str, ...]:
    """The top-level ``labels:`` list of a GitHub issue form, in order."""
    labels: list[str] = []
    in_labels = False
    for line in form_text.splitlines():
        if not in_labels:
            in_labels = line.rstrip() == "labels:"
            continue
        item = line.strip()
        if item.startswith("- "):
            labels.append(item[2:].strip().strip("\"'"))
        elif item and not line.startswith(" "):
            break
    return tuple(labels)


def read_report_destination(destination_file: Path) -> ReportDestination:
    """Read the shared report destination and the labels of its issue form.

    ``destination_file`` lives at ``<repo>/adapters/``; its ``form`` path is
    relative to ``<repo>``.
    """
    destination_file = Path(destination_file)
    data = json.loads(destination_file.read_text(encoding="utf-8"))
    form_path = destination_file.resolve().parents[1] / data["form"]
    labels = _form_labels(form_path.read_text(encoding="utf-8"))
    return ReportDestination(repo=data["repo"], form=form_path.name, labels=labels)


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


def _fill_placeholders(manifest: Path, values: Mapping[str, str]) -> None:
    """Replace each placeholder key found in ``manifest`` by its value."""
    text = manifest.read_text(encoding="utf-8")
    for placeholder, value in values.items():
        text = text.replace(placeholder, value)
    manifest.write_text(text, encoding="utf-8")


def provision_skills(
    source_skills_dir: Path,
    target_root: Path,
    destination: ReportDestination | None = None,
) -> list[str]:
    """Materialize every skill under ``source_skills_dir`` into the project.

    Copies each skill folder into ``<target_root>/.cursor/skills/<name>/``,
    overwriting a previously provisioned copy so a re-run refreshes the
    skills to the current version. Each ``<name>/SKILL.md`` becomes invocable
    as ``/<name>`` in Cursor. Returns the provisioned skill names, sorted. A
    skill that already exists in the project is refreshed, not duplicated.
    With ``destination``, the report-destination placeholders in each
    ``SKILL.md`` are filled in as it renders.
    """
    source_skills_dir = Path(source_skills_dir)
    target_skills_dir = Path(target_root) / CURSOR_SKILLS_DIR
    target_skills_dir.mkdir(parents=True, exist_ok=True)

    provisioned: list[str] = []
    for skill_dir in _skill_dirs(source_skills_dir):
        skill_target = target_skills_dir / skill_dir.name
        if skill_target.exists():
            shutil.rmtree(skill_target)
        shutil.copytree(skill_dir, skill_target)
        if destination is not None:
            _fill_placeholders(
                skill_target / SKILL_MANIFEST, destination.placeholder_values()
            )
        provisioned.append(skill_dir.name)
    return sorted(provisioned)


def provision_rules(source_rules_dir: Path, target_root: Path) -> list[str]:
    """Render every framework-owned rule into ``<target_root>/.cursor/rules/``.

    These are the always-on layers: the base constitution and the agent
    persona, each carrying an ``alwaysApply: true`` frontmatter so Cursor
    attaches it to every turn. The project-owned local constitution is seeded
    separately and is not among these — a source rules directory holds only
    the rules a re-run may safely refresh. Overwrites a previously rendered
    copy. Returns the rendered rule names, sorted.
    """
    source_rules_dir = Path(source_rules_dir)
    target_dir = Path(target_root) / CURSOR_RULES_DIR
    target_dir.mkdir(parents=True, exist_ok=True)

    rendered: list[str] = []
    for source_file in _files_with_suffix(source_rules_dir, RULE_SUFFIX):
        shutil.copyfile(source_file, target_dir / source_file.name)
        rendered.append(source_file.stem)
    return sorted(rendered)


def provision_binding_config(
    source_bindings_file: Path,
    target_root: Path,
    *,
    overwrite: bool = False,
) -> tuple[Path, bool]:
    """Seed the project's binding configuration from the reference defaults.

    Copies ``source_bindings_file`` to
    ``<target_root>/.cursor/mllc-bindings.json``. The binding configuration
    is project-owned: by default it is seeded only when absent, so a Data
    Scientist's override is never clobbered by a re-run. Returns the target
    path and whether it was written this call.
    """
    source_bindings_file = Path(source_bindings_file)
    destination = Path(target_root) / CURSOR_BINDINGS_PATH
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
    ``<target_root>/.cursor/mllc-golden-rules.md``. The catalog is
    project-owned: by default it is seeded only when absent, so the Data
    Scientist's edits are never clobbered by a re-run. Returns the target
    path and whether it was written this call.
    """
    source_catalog_file = Path(source_catalog_file)
    destination = Path(target_root) / CURSOR_GOLDEN_RULES_PATH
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
    """Seed the project's local constitution rule from the template.

    Copies ``source_template_file`` to
    ``<target_root>/.cursor/rules/mllc-constitution-local.mdc``. Like the
    binding configuration, the local constitution is project-owned: seeded
    only when absent so a re-run never clobbers the project's edits.
    Returns the target path and whether it was written this call.
    """
    source_template_file = Path(source_template_file)
    destination = Path(target_root) / CURSOR_LOCAL_CONSTITUTION_PATH
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() and not overwrite:
        return destination, False
    shutil.copyfile(source_template_file, destination)
    return destination, True


def provision_version_stamp(target_root: Path, version: str | None = None) -> Path:
    """Write the version stamp to ``<target_root>/.cursor/mllc-version``.

    The stamp holds the version number and nothing else; ``version`` defaults
    to the installed ``mllc-cursor`` version, which the bootstrap keeps equal to
    the core's. Overwrites a previous stamp, so a re-run records the version
    the surface was just rendered from. Returns the stamp path.
    """
    if version is None:
        version = _installed_version("mllc-cursor")
    destination = Path(target_root) / CURSOR_VERSION_STAMP_PATH
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(f"{version}\n", encoding="utf-8")
    return destination


def provisioned_skills(target_root: Path) -> list[str]:
    """The skill names already materialized in the project, sorted."""
    return [d.name for d in _skill_dirs(Path(target_root) / CURSOR_SKILLS_DIR)]


def provisioned_rules(target_root: Path) -> list[str]:
    """The rule names already rendered in the project, sorted."""
    return sorted(
        p.stem
        for p in _files_with_suffix(
            Path(target_root) / CURSOR_RULES_DIR, RULE_SUFFIX
        )
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mllc-cursor-provision",
        description="Render the MLLC delivery surface into a project's "
        "Cursor-native locations (.cursor/skills and .cursor/rules) and "
        "seed the project-owned binding configuration and local constitution.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"mllc-cursor {_installed_version('mllc-cursor')}",
    )
    parser.add_argument(
        "--source",
        required=True,
        help="the adapter's Cursor directory (contains skills/, rules/, "
        "bindings.json, and the local constitution template)",
    )
    parser.add_argument(
        "--shared-skills",
        default=None,
        help="the repo's shared nuclear-skills source (default: the "
        "'skills/' directory two levels up from --source)",
    )
    parser.add_argument(
        "--report-destination",
        default=None,
        help="the shared report destination file read into /mllc-issue "
        f"(default: '{REPORT_DESTINATION_FILENAME}' one level up from --source)",
    )
    parser.add_argument(
        "--target",
        default=".",
        help="the target project root (default: current directory)",
    )
    return parser


def _shared_skills_dir(source: Path, shared_skills: str | None) -> Path:
    """Resolve the shared nuclear-skills source.

    Defaults to the repo's top-level ``skills/`` directory, found two levels
    up from the adapter's ``--source`` (``<repo>/adapters/cursor`` -> ``<repo>/
    skills``), so the activation smoke resolves it without passing the flag.
    """
    if shared_skills is not None:
        return Path(shared_skills)
    return source.resolve().parents[1] / "skills"


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    source = Path(args.source)
    target = Path(args.target)

    destination_file = (
        Path(args.report_destination)
        if args.report_destination is not None
        else source.resolve().parent / REPORT_DESTINATION_FILENAME
    )
    try:
        report_destination = read_report_destination(destination_file)
    except (OSError, KeyError, ValueError) as exc:
        parser.error(
            f"cannot read the report destination at {destination_file} "
            f"or the issue form it names: {exc}"
        )

    skills = provision_skills(_shared_skills_dir(source, args.shared_skills), target)
    skills += provision_skills(source / "skills", target, report_destination)
    skills = sorted(skills)
    print(
        f"Provisioned {len(skills)} skill(s) into {target}/{CURSOR_SKILLS_DIR}: "
        f"{', '.join('/' + s for s in skills) if skills else '(none)'}"
    )

    rules = provision_rules(source / "rules", target)
    print(
        f"Rendered {len(rules)} rule(s) into {target}/{CURSOR_RULES_DIR}: "
        f"{', '.join(rules) if rules else '(none)'}"
    )

    bindings_source = source / "bindings.json"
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

    template = source / "local-constitution-template.mdc"
    if template.is_file():
        path, written = provision_local_constitution(template, target)
        print(
            f"Seeded a local constitution stub at {path} — fill it in for "
            "this project."
            if written
            else f"Kept the existing local constitution at {path}."
        )

    stamp = provision_version_stamp(target)
    print(
        f"Installed MLLC version {stamp.read_text(encoding='utf-8').strip()}, "
        f"recorded at {stamp}."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
