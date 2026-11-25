"""The MLLC Copilot adapter: render the delivery surface into Copilot primitives.

This package owns the Copilot adapter's materialization. It renders the
MLLC delivery surface — the ``/mllc`` router and the six ``/mllc-*`` stage
tokens, plus the shared stage metacontract and operations protocol — into
Copilot's native Agent Skills (``.github/skills/<name>/SKILL.md``, invocable
as ``/<name>``), renders the base constitution and the agent persona into
Copilot's always-on custom instructions (``.github/instructions/*.instructions.md``),
and seeds the project-owned binding configuration and local constitution. It
ships no behavioral wrapper over the core: the rendered surface reaches the
deterministic core through the harness-agnostic ``mllc-core`` CLI.
"""
