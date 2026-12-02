"""Activation smoke for the Copilot adapter.

This is the quick, light check each non-reference adapter carries: after
the adapter activates (the bootstrap's rendering step, run here through
``provision.main`` exactly as the bootstrap invokes it), the ``/mllc``
router and the six ``/mllc-*`` stage tokens are materialized into Copilot's
native Agent Skills and are invocable.

It is deliberately light. It does not drive the black-box behavioral
journey from a PRD to a modeling close — that journey is exercised in Kiro,
the reference harness, and full behavioral portability to Copilot is
deferred. This smoke asserts activation only: the surface rendered, the
tokens are present and invocable, the skills the bindings name are
provisioned, and activation created no canonical state.
"""

from __future__ import annotations

import json
from pathlib import Path

from mllc_copilot.provision import (
    COPILOT_BINDINGS_PATH,
    COPILOT_INSTRUCTIONS_DIR,
    COPILOT_LOCAL_CONSTITUTION_PATH,
    COPILOT_SKILLS_DIR,
    SKILL_MANIFEST,
    main,
)

# The delivery surface's logical command tokens (MLLC-owned literal names):
# the /mllc router plus the six stage tokens. The Copilot adapter must
# expose exactly these as invocable command skills. (The optional
# /mllc-deploy is not part of this surface yet: the Kiro reference harness
# already carries it; this adapter's portability is deferred.)
ROUTER_TOKEN = "mllc"
STAGE_TOKENS = (
    "mllc-intake",
    "mllc-understand",
    "mllc-observe",
    "mllc-features",
    "mllc-dataset",
    "mllc-model",
)
# /mllc-config and /mllc-discovery are support tokens, not stages: the first
# administers the project's configuration, the second runs the optional
# discovery before intake.
SUPPORT_TOKENS = ("mllc-config", "mllc-discovery")
COMMAND_TOKENS = (ROUTER_TOKEN, *STAGE_TOKENS, *SUPPORT_TOKENS)

# The shared contracts the stage skills lean on, rendered as on-demand
# support skills alongside the command tokens.
SUPPORT_SKILLS = ("mllc-metacontract", "mllc-operations")

# The surface's own skills (tokens plus the shared contracts).
SURFACE_SKILLS = (*COMMAND_TOKENS, *SUPPORT_SKILLS)

# Shared skills a support token runs through. No stage binds them, but the
# token needs them in the project: /mllc-discovery runs through
# discover-initiative.
SUPPORT_TOKEN_SKILLS = ("discover-initiative",)


def _expected_skills(adapter_dir: Path) -> list[str]:
    """Every skill activation materializes: the surface's own, plus each skill
    the adapter's binding configuration names (nuclear and support)."""
    bindings = json.loads((adapter_dir / "bindings.json").read_text(encoding="utf-8"))["bindings"]
    bound = {
        skill
        for entry in bindings.values()
        for skill in [entry["nuclear"], *entry["support"]]
    }
    return sorted({*SURFACE_SKILLS, *bound, *SUPPORT_TOKEN_SKILLS})


def _activate(adapter_dir: Path, project: Path) -> int:
    """Activate the adapter the way the bootstrap does: render the surface."""
    return main(["--source", str(adapter_dir), "--target", str(project)])


def _frontmatter(body: str) -> str:
    """The YAML frontmatter block of a markdown file, or '' if there is none."""
    if not body.lstrip().startswith("---"):
        return ""
    # Split on the fences: body is "---\n<frontmatter>\n---\n<rest>".
    return body.split("---", 2)[1]


def test_activation_exposes_exactly_the_expected_skills(
    adapter_dir: Path, project: Path
) -> None:
    assert _activate(adapter_dir, project) == 0

    skills_dir = project / COPILOT_SKILLS_DIR
    rendered = sorted(
        child.name for child in skills_dir.iterdir() if (child / SKILL_MANIFEST).is_file()
    )
    assert rendered == _expected_skills(adapter_dir)


def test_every_command_token_is_invocable_after_activation(
    adapter_dir: Path, project: Path
) -> None:
    # Invocable in Copilot means: an Agent Skill folder <token>/SKILL.md
    # exists, so typing /<token> runs it; its frontmatter declares
    # `name: <token>` (the identifier Copilot binds the slash command to);
    # it carries a description (how Copilot discovers it); and the body is
    # not empty.
    _activate(adapter_dir, project)
    skills_dir = project / COPILOT_SKILLS_DIR

    for token in COMMAND_TOKENS:
        manifest = skills_dir / token / SKILL_MANIFEST
        assert manifest.is_file(), f"/{token} did not materialize"
        body = manifest.read_text(encoding="utf-8")
        frontmatter = _frontmatter(body)
        assert frontmatter, f"/{token} has no frontmatter"
        assert f"name: {token}" in frontmatter, (
            f"/{token} must declare `name: {token}` to be invocable as /{token}"
        )
        assert "description:" in frontmatter, (
            f"/{token} needs a description for Copilot to discover it"
        )
        # The body after the frontmatter is non-empty instruction content.
        assert body.split("---", 2)[2].strip(), f"/{token} rendered empty"


def test_support_skills_are_materialized(adapter_dir: Path, project: Path) -> None:
    # The shared metacontract and operations protocol render as skills too,
    # so a stage skill that references them can load them on demand.
    _activate(adapter_dir, project)
    skills_dir = project / COPILOT_SKILLS_DIR

    for name in SUPPORT_SKILLS:
        manifest = skills_dir / name / SKILL_MANIFEST
        assert manifest.is_file(), f"support skill {name} did not materialize"
        frontmatter = _frontmatter(manifest.read_text(encoding="utf-8"))
        assert f"name: {name}" in frontmatter, name


def _bound_skills(project: Path) -> set[str]:
    """Every skill the seeded bindings name, nuclear and support alike."""
    bindings = json.loads((project / COPILOT_BINDINGS_PATH).read_text(encoding="utf-8"))
    return {
        skill
        for entry in bindings["bindings"].values()
        for skill in [entry["nuclear"], *entry["support"]]
    }


def test_activation_provisions_every_skill_the_bindings_name(adapter_dir: Path, project: Path) -> None:
    # A binding never names a skill the harness lacks: the support skills
    # (data-explorer, feature-builder, feature-constructor,
    # s3-persistence-explorer, ...) travel with the nuclear ones.
    _activate(adapter_dir, project)
    skills_dir = project / COPILOT_SKILLS_DIR

    bound = _bound_skills(project)
    assert {"data-explorer", "feature-builder", "feature-constructor"} <= bound
    for skill in sorted(bound):
        assert (skills_dir / skill / "SKILL.md").is_file(), f"{skill} is bound but was not provisioned"


def test_activation_provisions_the_skills_the_support_tokens_run_through(
    adapter_dir: Path, project: Path
) -> None:
    # discover-initiative is bound to no stage, so the bindings never name
    # it; /mllc-discovery still needs it beside the surface.
    _activate(adapter_dir, project)
    skills_dir = project / COPILOT_SKILLS_DIR
    for skill in SUPPORT_TOKEN_SKILLS:
        assert (skills_dir / skill / SKILL_MANIFEST).is_file(), f"{skill} was not provisioned"
        assert f"`{skill}`" in (skills_dir / "mllc-discovery" / SKILL_MANIFEST).read_text(encoding="utf-8")


def test_jupyter_notebook_is_neither_bound_nor_provisioned(adapter_dir: Path, project: Path) -> None:
    _activate(adapter_dir, project)
    assert "jupyter-notebook" not in _bound_skills(project)
    assert not (project / COPILOT_SKILLS_DIR / "jupyter-notebook").exists()


def test_deploy_stays_out_of_copilot(adapter_dir: Path, project: Path) -> None:
    # The deploy stage is not part of the Copilot surface: no binding for it,
    # and the skill that only deploy binds is not provisioned.
    _activate(adapter_dir, project)
    bindings = json.loads((project / COPILOT_BINDINGS_PATH).read_text(encoding="utf-8"))
    assert "deploy" not in bindings["bindings"]
    assert not (project / COPILOT_SKILLS_DIR / "sagemaker-mlops-pipeline").exists()


def test_instructions_render_as_always_on_custom_instructions(
    adapter_dir: Path, project: Path
) -> None:
    # The base constitution and the agent persona render as Copilot custom
    # instructions. An instruction attaches to a turn only when its
    # frontmatter scopes it; `applyTo: '**'` makes it always-on, mirroring
    # the Kiro surface where the constitution is always-on steering. Every
    # shipped instruction must therefore carry an applyTo of '**'.
    _activate(adapter_dir, project)
    instructions_dir = project / COPILOT_INSTRUCTIONS_DIR

    expected = {
        "mllc-constitution.instructions.md",
        "mllc-agent.instructions.md",
        "mllc-constitution-local.instructions.md",
    }
    rendered = {p.name for p in instructions_dir.glob("*.instructions.md")}
    assert rendered == expected

    for name in expected:
        body = (instructions_dir / name).read_text(encoding="utf-8")
        frontmatter = _frontmatter(body)
        assert frontmatter, f"{name} has no frontmatter"
        assert "applyTo: '**'" in frontmatter, (
            f"{name} must be always-on (applyTo: '**')"
        )


def test_activation_seeds_the_binding_config_and_local_constitution(
    adapter_dir: Path, project: Path
) -> None:
    _activate(adapter_dir, project)
    assert (project / COPILOT_BINDINGS_PATH).is_file()
    assert (project / COPILOT_LOCAL_CONSTITUTION_PATH).is_file()


def test_activation_creates_no_canonical_state(adapter_dir: Path, project: Path) -> None:
    # Activation renders a surface; it never initializes an initiative or
    # writes the journal. The behavioral journey that would do so is
    # deferred to runtime (and exercised in Kiro), so a bare activation
    # leaves no .mllc/ state root behind.
    _activate(adapter_dir, project)
    assert not (project / ".mllc").exists()


def test_activation_is_idempotent(adapter_dir: Path, project: Path) -> None:
    # Re-running the bootstrap refreshes the surface without duplicating
    # skills or instructions.
    _activate(adapter_dir, project)
    _activate(adapter_dir, project)

    skills_dir = project / COPILOT_SKILLS_DIR
    skills = sorted(
        child.name for child in skills_dir.iterdir() if (child / SKILL_MANIFEST).is_file()
    )
    assert skills == _expected_skills(adapter_dir)
