"""Materialize the MLLC delivery surface into a project's Kiro-native layout.

MLLC is agnostic of the harness; each harness adapter renders the same
delivery surface into that harness's own native primitives. Kiro — the
reference harness, shared identically by the Kiro IDE and the Kiro CLI —
expects the surface under ``<project>/.kiro/``:

* **steering** files under ``.kiro/steering/`` — the ``/mllc`` router, the
  seven ``/mllc-*`` stage tokens, and the ``/mllc-issue`` support token render
  as manual-inclusion steering (invoked by their token), and the base
  constitution and the stage metacontract render alongside them;
* the **agent** under ``.kiro/agents/`` — the persona that drives the
  pipeline and loads the skills through ``skill://``;
* the **skills** under ``.kiro/skills/``, one folder per skill, each with a
  ``SKILL.md`` the agent loads through ``skill://`` — the nuclear skills come
  from the repo's shared skills source, and the adapter's own surface skills
  (the operations protocol) come from ``skills/`` beside this adapter;
* the project-owned **binding configuration** at ``.kiro/mllc-bindings.json``,
  the **golden rule catalog** at ``.kiro/mllc-golden-rules.md``
  and the project-owned **local constitution** at
  ``.kiro/steering/mllc-constitution-local.md``;
* the **version stamp** at ``.kiro/mllc-version`` — the installed MLLC version
  and nothing else, rewritten on every run, which the ``/mllc`` router
  compares with the core's version;
* the **report destination** — read from the file shared by every adapter
  (``<repo>/adapters/issue-destination.json`` and the issue form it names)
  and rendered into the ``/mllc-issue`` steering, never seeded as project
  configuration.

This module owns that materialization for the Kiro adapter and is the single
authority the bootstrap and the activation smoke both call. The framework
provisions the surface; it never asks the Data Scientist to install or author
it. The binding configuration and the local constitution are project-owned:
seeded once and never clobbered, so an override survives re-provisioning.

The rendered surface reaches the deterministic core through the ``mllc-kiro``
wrapper (and, under it, the harness-agnostic ``mllc-core`` CLI); this module
imports nothing from the core. Materialization is file copying, plus filling
the report-destination placeholders in steering.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from importlib.metadata import version as _installed_version
import json
import shutil
import sys
from collections.abc import Mapping
from pathlib import Path

# Where the Kiro harness expects each kind of resource, relative to a
# project root. Steering is markdown whose frontmatter decides when it
# loads; an agent is a JSON persona; a skill is a folder with a SKILL.md.
KIRO_STEERING_DIR = ".kiro/steering"
KIRO_AGENTS_DIR = ".kiro/agents"
KIRO_SKILLS_DIR = ".kiro/skills"

STEERING_SUFFIX = ".md"
AGENT_SUFFIX = ".json"
SKILL_MANIFEST = "SKILL.md"

# The project-owned binding configuration, seeded from the adapter's
# reference defaults and never overwritten once present. The rendered
# surface reads it to resolve which skill carries each stage's work.
LOCAL_BINDINGS_FILENAME = "mllc-bindings.json"
KIRO_BINDINGS_PATH = f".kiro/{LOCAL_BINDINGS_FILENAME}"

# The project-owned golden rule catalog: one markdown file seeded from the
# reference catalog shared by every adapter, never overwritten once present.
# The core finds it in the configuration directory by this name.
LOCAL_GOLDEN_RULES_FILENAME = "mllc-golden-rules.md"
KIRO_GOLDEN_RULES_PATH = f".kiro/{LOCAL_GOLDEN_RULES_FILENAME}"
GOLDEN_RULES_SOURCE_FILENAME = "golden-rules.md"

# The project-owned local constitution, rendered as a Kiro steering file.
# It is the local layer of the effective constitution; the base layer is a
# framework-owned steering file that re-provisioning refreshes.
LOCAL_CONSTITUTION_FILENAME = "mllc-constitution-local.md"
KIRO_LOCAL_CONSTITUTION_PATH = f"{KIRO_STEERING_DIR}/{LOCAL_CONSTITUTION_FILENAME}"

# The version stamp: the MLLC version the surface was rendered from, as a bare
# number. The /mllc router compares it with the core's version to notice a
# surface that has fallen behind. Framework-owned: every provisioning run
# rewrites it.
VERSION_STAMP_FILENAME = "mllc-version"
KIRO_VERSION_STAMP_PATH = f".kiro/{VERSION_STAMP_FILENAME}"

# Where a report about MLLC goes. Defined once for every harness adapter in
# ``<repo>/adapters/issue-destination.json`` (the destination repository and
# the repo-relative path of the issue form the report follows); the form
# supplies the labels. Provisioning renders these values into the steering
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
        """The steering placeholder -> rendered value for this destination."""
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


def _render_files(
    source_dir: Path,
    target_dir: Path,
    suffix: str,
    values: Mapping[str, str] | None = None,
) -> list[str]:
    """Copy every ``suffix`` file from ``source_dir`` into ``target_dir``.

    Overwrites a previously rendered copy so a re-run refreshes the surface
    to the current version. With ``values``, each placeholder key found in a
    file is replaced by its value. Returns the rendered names (file stems),
    sorted.
    """
    target_dir.mkdir(parents=True, exist_ok=True)
    rendered: list[str] = []
    for source_file in _files_with_suffix(source_dir, suffix):
        destination = target_dir / source_file.name
        if values:
            text = source_file.read_text(encoding="utf-8")
            for placeholder, value in values.items():
                text = text.replace(placeholder, value)
            destination.write_text(text, encoding="utf-8")
        else:
            shutil.copyfile(source_file, destination)
        rendered.append(source_file.stem)
    return sorted(rendered)


def _skill_dirs(source_skills_dir: Path) -> list[Path]:
    """The skill folders under ``source_skills_dir`` (each has a SKILL.md)."""
    if not source_skills_dir.is_dir():
        return []
    return sorted(
        child
        for child in source_skills_dir.iterdir()
        if child.is_dir() and (child / SKILL_MANIFEST).is_file()
    )


def provision_steering(
    source_steering_dir: Path,
    target_root: Path,
    destination: ReportDestination | None = None,
) -> list[str]:
    """Render every steering file into ``<target_root>/.kiro/steering/``.

    This is the surface's command layer: the ``/mllc`` router, the seven
    ``/mllc-*`` stage tokens, and the ``/mllc-issue`` support token render
    as manual-inclusion steering (each ``<token>.md`` is invoked by typing
    ``/<token>``), and the base constitution and the stage metacontract
    render alongside them. With ``destination``, the report-destination
    placeholders are filled in as each file renders. The project-owned
    local constitution is seeded separately and is not among these — the
    source steering directory holds only the framework-owned files a re-run
    may safely refresh. Returns the rendered names, sorted; a re-run
    refreshes them without duplicating.
    """
    return _render_files(
        Path(source_steering_dir),
        Path(target_root) / KIRO_STEERING_DIR,
        STEERING_SUFFIX,
        destination.placeholder_values() if destination else None,
    )


def provision_agents(source_agents_dir: Path, target_root: Path) -> list[str]:
    """Render every agent persona into ``<target_root>/.kiro/agents/``.

    The MLLC agent drives the pipeline and loads the skills through
    ``skill://``. Returns the rendered agent names, sorted; a re-run
    refreshes them to the current version.
    """
    return _render_files(
        Path(source_agents_dir),
        Path(target_root) / KIRO_AGENTS_DIR,
        AGENT_SUFFIX,
    )


def provision_skills(source_skills_dir: Path, target_root: Path) -> list[str]:
    """Materialize every skill under ``source_skills_dir`` into the project.

    Copies each skill folder into ``<target_root>/.kiro/skills/<name>/``,
    overwriting a previously provisioned copy so a re-run refreshes the
    skills to the current version. Returns the provisioned skill names,
    sorted. A skill that already exists in the project is refreshed, not
    duplicated.
    """
    source_skills_dir = Path(source_skills_dir)
    target_skills_dir = Path(target_root) / KIRO_SKILLS_DIR
    target_skills_dir.mkdir(parents=True, exist_ok=True)

    provisioned: list[str] = []
    for skill_dir in _skill_dirs(source_skills_dir):
        destination = target_skills_dir / skill_dir.name
        if destination.exists():
            shutil.rmtree(destination)
        shutil.copytree(skill_dir, destination)
        provisioned.append(skill_dir.name)
    return provisioned


def provision_binding_config(
    source_bindings_file: Path,
    target_root: Path,
    *,
    overwrite: bool = False,
) -> tuple[Path, bool]:
    """Seed the project's binding configuration from the reference defaults.

    Copies ``source_bindings_file`` to
    ``<target_root>/.kiro/mllc-bindings.json``. The binding configuration is
    project-owned: by default it is seeded only when absent, so a Data
    Scientist's override is never clobbered by a re-run. Returns the target
    path and whether it was written this call.
    """
    source_bindings_file = Path(source_bindings_file)
    destination = Path(target_root) / KIRO_BINDINGS_PATH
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
    ``<target_root>/.kiro/mllc-golden-rules.md``. The catalog is
    project-owned: by default it is seeded only when absent, so the Data
    Scientist's edits are never clobbered by a re-run. Returns the target
    path and whether it was written this call.
    """
    source_catalog_file = Path(source_catalog_file)
    destination = Path(target_root) / KIRO_GOLDEN_RULES_PATH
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
    """Seed the project's local constitution steering from the template.

    Copies ``source_template_file`` to
    ``<target_root>/.kiro/steering/mllc-constitution-local.md``. Like the
    binding configuration, the local constitution is project-owned: seeded
    only when absent so a re-run never clobbers the project's edits.
    Returns the target path and whether it was written this call.
    """
    source_template_file = Path(source_template_file)
    destination = Path(target_root) / KIRO_LOCAL_CONSTITUTION_PATH
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() and not overwrite:
        return destination, False
    shutil.copyfile(source_template_file, destination)
    return destination, True


def provision_version_stamp(target_root: Path, version: str | None = None) -> Path:
    """Write the version stamp to ``<target_root>/.kiro/mllc-version``.

    The stamp holds the version number and nothing else; ``version`` defaults
    to the installed ``mllc-kiro`` version, which the bootstrap keeps equal to
    the core's. Overwrites a previous stamp, so a re-run records the version
    the surface was just rendered from. Returns the stamp path.
    """
    if version is None:
        version = _installed_version("mllc-kiro")
    destination = Path(target_root) / KIRO_VERSION_STAMP_PATH
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(f"{version}\n", encoding="utf-8")
    return destination


def provisioned_steering(target_root: Path) -> list[str]:
    """The steering names already rendered in the project, sorted."""
    return sorted(
        p.stem
        for p in _files_with_suffix(
            Path(target_root) / KIRO_STEERING_DIR, STEERING_SUFFIX
        )
    )


def provisioned_agents(target_root: Path) -> list[str]:
    """The agent names already rendered in the project, sorted."""
    return sorted(
        p.stem
        for p in _files_with_suffix(
            Path(target_root) / KIRO_AGENTS_DIR, AGENT_SUFFIX
        )
    )


def provisioned_skills(target_root: Path) -> list[str]:
    """The skill names already materialized in the project, sorted."""
    return [d.name for d in _skill_dirs(Path(target_root) / KIRO_SKILLS_DIR)]


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mllc-kiro-provision",
        description="Render the MLLC delivery surface into a project's "
        "Kiro-native locations (.kiro/steering, .kiro/agents, .kiro/skills) "
        "and seed the project-owned binding configuration and local "
        "constitution.",
    )
    parser.add_argument(
        "--source",
        required=True,
        help="the adapter's Kiro directory (contains steering/, agents/, "
        "skills/, bindings.json, and the local constitution template)",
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
    up from the adapter's ``--source`` (``<repo>/adapters/kiro`` -> ``<repo>/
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
        destination = read_report_destination(destination_file)
    except (OSError, KeyError, ValueError) as exc:
        parser.error(
            f"cannot read the report destination at {destination_file} "
            f"or the issue form it names: {exc}"
        )

    steering = provision_steering(source / "steering", target, destination)
    print(
        f"Rendered {len(steering)} steering file(s) into "
        f"{target}/{KIRO_STEERING_DIR}: "
        f"{', '.join(steering) if steering else '(none)'}"
    )

    agents = provision_agents(source / "agents", target)
    print(
        f"Rendered {len(agents)} agent(s) into {target}/{KIRO_AGENTS_DIR}: "
        f"{', '.join(agents) if agents else '(none)'}"
    )

    skills = provision_skills(_shared_skills_dir(source, args.shared_skills), target)
    skills += provision_skills(source / "skills", target)
    skills = sorted(skills)
    print(
        f"Provisioned {len(skills)} skill(s) into {target}/{KIRO_SKILLS_DIR}: "
        f"{', '.join(skills) if skills else '(none)'}"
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

    template = source / "local-constitution-template.md"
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
