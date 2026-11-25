"""Invoking a stage's bound skill inside its engineered context.

The framework never does a stage's scientific work itself. It composes the
engineered context for the stage, hands it to the stage's bound skill, and
lets the skill produce the work and present a **typed request**. The core
then registers that request; the skill never touches canonical state.

This module owns that hand-off. A skill is a callable that receives the
engineered context and returns one typed request — ``record-result``,
``decide``, or ``evaluate-golden-rule`` — or ``None`` when it changed
nothing. That single return value is the skill's only lever: it is handed
no state root, no journal, and no way to write ``.mllc/`` directly. So a
skill cannot skip a transition, write selection or validity, or persist an
effect; the most it can do is ask, and the core decides. A request the core
refuses comes back as a recoverable rejection with the journal untouched,
and a request naming an operation the wrapper does not expose is refused as
an error without touching state either.

Every stage is invoked the same way. There is no lightweight stage that
runs "under the contract" without a bound skill: the mechanism is uniform,
and a thin stage simply produces a thin result through its skill.

This function is the **executable specification** of that flow: it is what
the tests drive, and what a harness integration composes when it can call
the skill in-process. In a conversational harness the same flow runs across
the CLI — the agent composes the context with ``compose-context``, acts as
the bound skill, and records its work through the same typed operations —
so the guarantee that a skill reaches canonical state only through a typed
request is a property of the protocol, not a sandbox around the agent.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Optional

from mllc_kiro.adapter import STATUS_ERROR, STATUS_OK, run

# A skill receives the engineered context and returns a typed request, or
# ``None`` when it produced no state change. A typed request is
# ``{"operation": <one of the core operations>, "args": {...}}``.
SkillRequest = dict[str, Any]
Skill = Callable[[dict[str, Any]], Optional[SkillRequest]]


def invoke(
    stage: str,
    skill: Skill,
    *,
    root: str | Path = ".mllc",
    catalog_path: str | None = None,
    binding_config_path: str | None = None,
    artifact_root: str | None = None,
) -> dict[str, Any]:
    """Invoke ``skill`` for ``stage`` inside its engineered context.

    Composes the engineered context, hands it to the skill, and runs the
    typed request the skill returns through the core. Returns the uniform
    envelope of the underlying operation, tagged with ``invoked_stage``. If
    the context cannot be composed (for example no initiative exists yet),
    that envelope is returned unchanged and the skill is never called.

    The composed context carries the artifact location the stage's skill
    writes under; ``artifact_root`` overrides the harness-native default.
    """
    context_env = run(
        "compose-context",
        {
            "stage": stage,
            "catalog_path": catalog_path,
            "binding_config_path": binding_config_path,
            "artifact_root": artifact_root,
        },
        root=root,
    )
    if context_env["status"] != STATUS_OK:
        # The context could not be composed; there is nothing to hand the
        # skill. Surface the rejection as-is.
        return context_env

    context = context_env["data"]
    request = skill(context)

    if request is None:
        return {
            "status": STATUS_OK,
            "operation": "invoke",
            "invoked_stage": stage,
            "data": {
                "stage": stage,
                "changed": False,
                "reason": "the skill produced no state change",
            },
        }

    if not isinstance(request, dict) or "operation" not in request:
        return {
            "status": STATUS_ERROR,
            "operation": "invoke",
            "invoked_stage": stage,
            "message": (
                "a skill must return a typed request "
                "{'operation': ..., 'args': {...}} or None"
            ),
        }

    operation = request["operation"]
    op_args = request.get("args", {})
    envelope = dict(run(operation, op_args, root=root))
    envelope["invoked_stage"] = stage
    return envelope
