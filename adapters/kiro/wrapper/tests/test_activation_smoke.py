"""Activation smoke for the Kiro CLI adapter.

Kiro is MLLC's reference harness, and the Kiro IDE and the Kiro CLI are the
same harness with the same native primitives — ``.kiro/steering``,
``.kiro/agents``, and skills loaded through ``skill://`` (ADR-0003). The one
Kiro adapter therefore serves both. The behavioral journey from a PRD to a
modeling close is exercised in that harness as the primary seam; this module
is the quick, light activation check the Kiro CLI carries alongside the
Cursor and Copilot smokes.

It activates the adapter the way the bootstrap does — ``provision.main``,
the single surface-rendering authority the bootstrap invokes — and asserts
activation only: the ``/mllc`` router, the seven ``/mllc-*`` stage tokens, and
the ``/mllc-issue`` support token materialize into Kiro's native primitives
and are invocable, the agent and
skills are provisioned, the project-owned configuration is seeded, and
activation created no canonical ``.mllc/`` state. It deliberately does not
drive the end-to-end behavioral journey; full portability is accepted
against Kiro and is not re-proven here.
"""

from __future__ import annotations

import json
from pathlib import Path

from mllc_kiro.provision import (
    KIRO_AGENTS_DIR,
    KIRO_BINDINGS_PATH,
    KIRO_LOCAL_CONSTITUTION_PATH,
    KIRO_SKILLS_DIR,
    KIRO_STEERING_DIR,
    main,
)

# The delivery surface's logical tokens (MLLC-owned literal names). The
# Kiro adapter must expose exactly these, no more and no fewer: the /mllc
# router, the six obligatory stage tokens, the optional /mllc-deploy
# (ADR-0005), the seventh stage, and the /mllc-issue support token
# (ADR-0010), which is not a stage.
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
SUPPORT_TOKENS = ("mllc-issue", "mllc-config", "mllc-discovery")
ALL_TOKENS = (ROUTER_TOKEN, *STAGE_TOKENS, *SUPPORT_TOKENS)

# On Kiro the command layer renders as steering: the router and the stage
# tokens are the steering files that self-identify as a slash token, i.e.
# whose body carries a "# /<token>" heading. The base constitution and the
# metacontract render into the same directory but are not tokens.
TOKEN_HEADING = "# /{token}"


def _activate(adapter_dir: Path, project: Path) -> int:
    """Activate the adapter the way the bootstrap does: render the surface."""
    return main(["--source", str(adapter_dir), "--target", str(project)])


def _rendered_tokens(project: Path) -> list[str]:
    """The steering files that materialized as invocable /mllc-* tokens."""
    steering_dir = project / KIRO_STEERING_DIR
    tokens: list[str] = []
    for steering_file in steering_dir.glob("*.md"):
        body = steering_file.read_text(encoding="utf-8")
        if TOKEN_HEADING.format(token=steering_file.stem) in body:
            tokens.append(steering_file.stem)
    return sorted(tokens)


def _is_manual_inclusion(steering_file: Path) -> bool:
    """Whether a steering file is manual-inclusion (a token/shortcut)."""
    body = steering_file.read_text(encoding="utf-8")
    if not body.lstrip().startswith("---"):
        return False  # no frontmatter at all -> always-on steering
    return "inclusion: manual" in body.split("---", 2)[1]


def test_activation_exposes_exactly_the_mllc_tokens(adapter_dir: Path, project: Path) -> None:
    assert _activate(adapter_dir, project) == 0
    assert _rendered_tokens(project) == sorted(ALL_TOKENS)


def test_every_mllc_token_is_invocable_after_activation(adapter_dir: Path, project: Path) -> None:
    # Invocable in Kiro means: a steering file named <token>.md exists, so
    # the token resolves to it; it is a manual-inclusion steering file (a
    # shortcut the Data Scientist invokes, not always-on context); it is
    # not empty; and it self-identifies as its token so the agent and the
    # Data Scientist both see which entry point it is.
    _activate(adapter_dir, project)
    steering_dir = project / KIRO_STEERING_DIR

    for token in ALL_TOKENS:
        steering_file = steering_dir / f"{token}.md"
        assert steering_file.is_file(), f"/{token} did not materialize"
        body = steering_file.read_text(encoding="utf-8")
        assert body.strip(), f"/{token} rendered empty"
        assert body.lstrip().startswith("---"), f"/{token} has no frontmatter"
        frontmatter = body.split("---", 2)[1]
        assert "inclusion: manual" in frontmatter, (
            f"/{token} must be manual-inclusion steering to be a shortcut"
        )
        assert TOKEN_HEADING.format(token=token) in body


def test_the_constitution_and_metacontract_render_alongside_the_tokens(adapter_dir: Path, project: Path) -> None:
    # The base constitution is always-on steering — it loads on every turn,
    # so it is not manual-inclusion. The stage metacontract renders beside
    # the tokens. Neither is a slash token.
    _activate(adapter_dir, project)
    steering_dir = project / KIRO_STEERING_DIR

    constitution = steering_dir / "mllc-constitution.md"
    assert constitution.is_file()
    assert not _is_manual_inclusion(constitution), (
        "the base constitution must stay always-on, not manual-inclusion"
    )

    assert (steering_dir / "mllc-metacontract.md").is_file()
    assert "mllc-constitution" not in _rendered_tokens(project)
    assert "mllc-metacontract" not in _rendered_tokens(project)


def test_activation_renders_the_agent_that_drives_the_tokens(adapter_dir: Path, project: Path) -> None:
    _activate(adapter_dir, project)
    agent = project / KIRO_AGENTS_DIR / "mllc.json"
    assert agent.is_file(), "the MLLC agent did not materialize"
    persona = json.loads(agent.read_text(encoding="utf-8"))
    # The persona drives the pipeline by invoking the stage tokens, so it
    # names them; a bare persona that never references the surface would
    # leave the tokens orphaned.
    prompt = persona.get("prompt", "")
    for token in (*STAGE_TOKENS, *SUPPORT_TOKENS):
        assert f"/{token}" in prompt, f"the agent does not drive /{token}"


def test_activation_provisions_the_skills_the_bindings_resolve(adapter_dir: Path, project: Path) -> None:
    # Activation materializes the skills the surface runs through. The
    # operations protocol skill is always provisioned, and every stage's
    # bound nuclear skill lands under .kiro/skills/ so a token resolves to a
    # real skill rather than fixture-depth work.
    _activate(adapter_dir, project)
    skills_dir = project / KIRO_SKILLS_DIR
    assert (skills_dir / "mllc-operations" / "SKILL.md").is_file()

    bindings = json.loads((project / KIRO_BINDINGS_PATH).read_text(encoding="utf-8"))
    for stage, entry in bindings["bindings"].items():
        nuclear = entry["nuclear"]
        assert (skills_dir / nuclear / "SKILL.md").is_file(), (
            f"stage {stage} binds {nuclear}, which was not provisioned"
        )


def _bound_skills(project: Path) -> set[str]:
    """Every skill the seeded bindings name, nuclear and support alike."""
    bindings = json.loads((project / KIRO_BINDINGS_PATH).read_text(encoding="utf-8"))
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
    skills_dir = project / KIRO_SKILLS_DIR

    bound = _bound_skills(project)
    assert {"data-explorer", "feature-builder", "feature-constructor", "s3-persistence-explorer"} <= bound
    for skill in sorted(bound):
        assert (skills_dir / skill / "SKILL.md").is_file(), f"{skill} is bound but was not provisioned"


def test_jupyter_notebook_is_neither_bound_nor_provisioned(adapter_dir: Path, project: Path) -> None:
    _activate(adapter_dir, project)
    assert "jupyter-notebook" not in _bound_skills(project)
    assert not (project / KIRO_SKILLS_DIR / "jupyter-notebook").exists()


def test_activation_seeds_the_binding_config_and_local_constitution(adapter_dir: Path, project: Path) -> None:
    _activate(adapter_dir, project)
    assert (project / KIRO_BINDINGS_PATH).is_file()
    assert (project / KIRO_LOCAL_CONSTITUTION_PATH).is_file()


def test_activation_creates_no_canonical_state(adapter_dir: Path, project: Path) -> None:
    # Activation renders a surface; it never initializes an initiative or
    # writes the journal. The behavioral journey that would do so runs at
    # runtime (and is exercised in Kiro), so a bare activation leaves no
    # .mllc/ state root behind.
    _activate(adapter_dir, project)
    assert not (project / ".mllc").exists()


def test_activation_is_idempotent(adapter_dir: Path, project: Path) -> None:
    # Re-running the bootstrap refreshes the surface without duplicating the
    # tokens, the agent, or the skills.
    _activate(adapter_dir, project)
    _activate(adapter_dir, project)

    assert _rendered_tokens(project) == sorted(ALL_TOKENS)
    assert len(list((project / KIRO_AGENTS_DIR).glob("*.json"))) == 1
