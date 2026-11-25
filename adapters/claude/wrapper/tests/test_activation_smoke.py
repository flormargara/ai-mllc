"""Activation smoke for the Claude Code adapter.

Claude Code is at functional parity with Kiro in V1: the adapter renders the
delivery surface as Agent Skills plus always-on rules, and provisions the
same nuclear skills Kiro does. This is the quick, light activation check the
adapter carries alongside the Kiro and Copilot smokes.

It activates the adapter the way the bootstrap does — ``provision.main``, the
single surface-rendering authority the bootstrap invokes — and asserts
activation only: the ``/mllc`` router, the seven ``/mllc-*`` stage tokens, and
the ``/mllc-config`` support token materialize as skills and are invocable, the shared metacontract and
operations render as support skills, the nuclear skills the bindings resolve
are provisioned, the constitution and agent persona render as always-on
rules, the project-owned configuration is seeded, and activation created no
canonical ``.mllc/`` state.

The end-to-end behavioral journey — a PRD to a modeling close in its three
variants — is validated by human attestation in a real Claude Code instance,
which needs the skills' real backing; this smoke stops at activation.
"""

from __future__ import annotations

import json
from pathlib import Path

from mllc_claude.provision import (
    CLAUDE_BINDINGS_PATH,
    CLAUDE_LOCAL_CONSTITUTION_PATH,
    CLAUDE_RULES_DIR,
    CLAUDE_SKILLS_DIR,
    main,
)

# The delivery surface's logical tokens (MLLC-owned literal names). The Claude Code
# adapter exposes the /mllc router, the six obligatory stage tokens, the
# optional /mllc-deploy — the seventh stage — and the /mllc-config support
# token, which is not a stage. /mllc-issue is not shipped: there is no
# report destination for this adapter.
ROUTER_TOKEN = "mllc"
STAGE_TOKENS = (
    "mllc-intake",
    "mllc-understand",
    "mllc-observe",
    "mllc-features",
    "mllc-dataset",
    "mllc-model",
    "mllc-deploy",
)
SUPPORT_TOKENS = ("mllc-config",)
ALL_TOKENS = (ROUTER_TOKEN, *STAGE_TOKENS, *SUPPORT_TOKENS)

# The two shared support skills the stage skills lean on. They are provisioned
# as skills the agent loads by their description, not as user-facing tokens.
SUPPORT_SKILLS = ("mllc-metacontract", "mllc-operations")

# A surface skill self-identifies as its slash token with a "# /<token>"
# heading; the support skills and the nuclear skills do not.
TOKEN_HEADING = "# /{token}"


def _activate(adapter_dir: Path, project: Path) -> int:
    """Activate the adapter the way the bootstrap does: render the surface."""
    return main(["--source", str(adapter_dir), "--target", str(project)])


def _skill_body(project: Path, name: str) -> str:
    return (project / CLAUDE_SKILLS_DIR / name / "SKILL.md").read_text(encoding="utf-8")


def _invocable_tokens(project: Path) -> list[str]:
    """The provisioned skills that self-identify as an invocable /mllc token."""
    skills_dir = project / CLAUDE_SKILLS_DIR
    tokens: list[str] = []
    for skill_md in skills_dir.glob("*/SKILL.md"):
        name = skill_md.parent.name
        if TOKEN_HEADING.format(token=name) in skill_md.read_text(encoding="utf-8"):
            tokens.append(name)
    return sorted(tokens)


def test_activation_exposes_exactly_the_mllc_tokens_as_skills(adapter_dir: Path, project: Path) -> None:
    assert _activate(adapter_dir, project) == 0
    # The router, the seven stage tokens, and the support token are the
    # invocable surface — no more and no fewer. The support and nuclear skills carry no slash heading.
    assert _invocable_tokens(project) == sorted(ALL_TOKENS)


def test_every_mllc_token_is_invocable_after_activation(adapter_dir: Path, project: Path) -> None:
    # Invocable in Claude Code means: a skill folder <token>/SKILL.md exists, so
    # typing /<token> runs it; its frontmatter declares name: <token>; the
    # body self-identifies as its token; and it is not empty.
    _activate(adapter_dir, project)

    for token in ALL_TOKENS:
        skill_md = project / CLAUDE_SKILLS_DIR / token / "SKILL.md"
        assert skill_md.is_file(), f"/{token} did not materialize"
        body = skill_md.read_text(encoding="utf-8")
        assert body.lstrip().startswith("---"), f"/{token} has no frontmatter"
        frontmatter = body.split("---", 2)[1]
        assert f"name: {token}" in frontmatter, (
            f"/{token} must declare name: {token} to be invocable as /{token}"
        )
        assert TOKEN_HEADING.format(token=token) in body


def test_the_support_skills_render_as_skills_without_a_user_token(adapter_dir: Path, project: Path) -> None:
    # The metacontract and the operations protocol are provisioned as skills
    # the agent loads by their description, not as user-facing /mllc tokens.
    _activate(adapter_dir, project)
    for name in SUPPORT_SKILLS:
        assert (project / CLAUDE_SKILLS_DIR / name / "SKILL.md").is_file()
        assert name not in _invocable_tokens(project)


def test_activation_provisions_the_nuclear_skills_the_bindings_resolve(adapter_dir: Path, project: Path) -> None:
    # At parity with Kiro, activation materializes the nuclear skill every
    # stage binds under .claude/skills/, so a token resolves to a real skill
    # rather than fixture-depth work — including the optional deploy stage.
    _activate(adapter_dir, project)
    skills_dir = project / CLAUDE_SKILLS_DIR

    bindings = json.loads((project / CLAUDE_BINDINGS_PATH).read_text(encoding="utf-8"))
    for stage, entry in bindings["bindings"].items():
        nuclear = entry["nuclear"]
        assert (skills_dir / nuclear / "SKILL.md").is_file(), (
            f"stage {stage} binds {nuclear}, which was not provisioned"
        )
    # The deploy stage's nuclear skill is the one Kiro also ships.
    assert (skills_dir / "sagemaker-mlops-pipeline" / "SKILL.md").is_file()


def _bound_skills(project: Path) -> set[str]:
    """Every skill the seeded bindings name, nuclear and support alike."""
    bindings = json.loads((project / CLAUDE_BINDINGS_PATH).read_text(encoding="utf-8"))
    return {
        skill
        for entry in bindings["bindings"].values()
        for skill in [entry["nuclear"], *entry["support"]]
    }


def test_activation_provisions_every_skill_the_bindings_name(adapter_dir: Path, project: Path) -> None:
    # A binding never names a skill the harness lacks: the support skills
    # (feature-store-explorer, feature-builder, feature-constructor,
    # s3-persistence-explorer, ...) travel with the nuclear ones.
    _activate(adapter_dir, project)
    skills_dir = project / CLAUDE_SKILLS_DIR

    bound = _bound_skills(project)
    assert {"feature-store-explorer", "feature-builder", "feature-constructor", "s3-persistence-explorer"} <= bound
    for skill in sorted(bound):
        assert (skills_dir / skill / "SKILL.md").is_file(), f"{skill} is bound but was not provisioned"


def test_jupyter_notebook_is_neither_bound_nor_provisioned(adapter_dir: Path, project: Path) -> None:
    _activate(adapter_dir, project)
    assert "jupyter-notebook" not in _bound_skills(project)
    assert not (project / CLAUDE_SKILLS_DIR / "jupyter-notebook").exists()


def test_the_constitution_and_persona_render_as_always_applied_rules(adapter_dir: Path, project: Path) -> None:
    # The base and local constitution and the agent persona load on every
    # turn, mirroring the Kiro surface where the constitution is always-on
    # steering. They must be Always rules.
    _activate(adapter_dir, project)
    rules_dir = project / CLAUDE_RULES_DIR

    expected = {"mllc-agent", "mllc-constitution", "mllc-constitution-local"}
    rendered = {p.stem for p in rules_dir.glob("*.md")}
    assert rendered == expected

    # Claude Code loads every .claude/rules/*.md at session start unless its
    # frontmatter scopes it with ``paths``; these carry no frontmatter at all.
    for name in expected:
        body = (rules_dir / f"{name}.md").read_text(encoding="utf-8")
        assert not body.lstrip().startswith("---"), f"{name} must load on every session"


def test_the_agent_describes_skills_and_drops_the_provisioning_hedge(adapter_dir: Path, project: Path) -> None:
    # At parity the persona drives all seven stage tokens, and the activation
    # hedge ("if the skill is not provisioned here, say so and do not
    # fabricate") is gone: the nuclear skills are provisioned, so there is
    # nothing to hedge.
    _activate(adapter_dir, project)
    agent = (project / CLAUDE_RULES_DIR / "mllc-agent.md").read_text(encoding="utf-8")

    for token in (*STAGE_TOKENS, *SUPPORT_TOKENS):
        assert f"/{token}" in agent, f"the persona does not drive /{token}"
    assert "Agent Skills" in agent, "the persona should describe the surface as skills"
    assert "not yet provisioned" not in agent
    assert "activation adapter" not in agent


def test_activation_seeds_the_binding_config_and_local_constitution(adapter_dir: Path, project: Path) -> None:
    _activate(adapter_dir, project)
    assert (project / CLAUDE_BINDINGS_PATH).is_file()
    assert (project / CLAUDE_LOCAL_CONSTITUTION_PATH).is_file()


def test_activation_creates_no_canonical_state(adapter_dir: Path, project: Path) -> None:
    # Activation renders a surface; it never initializes an initiative or
    # writes the journal. The behavioral journey that would do so is driven at
    # runtime, so a bare activation leaves no .mllc/ state root behind.
    _activate(adapter_dir, project)
    assert not (project / ".mllc").exists()


def test_activation_is_idempotent(adapter_dir: Path, project: Path) -> None:
    # Re-running the bootstrap refreshes the surface without duplicating the
    # skills or the rules.
    _activate(adapter_dir, project)
    _activate(adapter_dir, project)

    assert _invocable_tokens(project) == sorted(ALL_TOKENS)
    assert {p.stem for p in (project / CLAUDE_RULES_DIR).glob("*.md")} == {
        "mllc-agent",
        "mllc-constitution",
        "mllc-constitution-local",
    }
