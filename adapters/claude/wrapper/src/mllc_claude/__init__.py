"""The MLLC Claude Code adapter: render the delivery surface into Claude Code primitives.

This package owns the Claude Code adapter's materialization. It renders the
MLLC delivery surface — the ``/mllc`` router, the ``/mllc-*`` stage tokens and
the ``/mllc-config`` support token — as skills under ``.claude/skills/``,
renders the base constitution and the agent persona as always-on rules under
``.claude/rules/``, and seeds the project-owned configuration. It ships no
behavioral wrapper over the core: the rendered surface reaches the
deterministic core through the harness-agnostic ``mllc-core`` CLI.
"""
