"""The MLLC Cursor adapter: render the delivery surface into Cursor primitives.

This package owns the Cursor adapter's materialization. It renders the
MLLC delivery surface — the ``/mllc`` router and the six ``/mllc-*`` stage
tokens — into Cursor's native command files, renders the effective
constitution, the stage metacontract, the operations protocol, and the
agent persona into Cursor's native rule files, and seeds the project-owned
binding configuration. It ships no behavioral wrapper over the core: the
rendered surface reaches the deterministic core through the harness-agnostic
``mllc-core`` CLI.
"""
