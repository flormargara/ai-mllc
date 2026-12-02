#!/usr/bin/env bash
# MLLC bootstrap for the Copilot adapter.
#
# In a clean project repo, this installs the mllc-core CLI (the
# harness-agnostic deterministic core the surface talks to) and this
# adapter's thin renderer (mllc-copilot), then renders the MLLC delivery
# surface into Copilot's native primitives so it becomes invocable:
#
#   - the /mllc router, the six /mllc-* stage tokens and the /mllc-config and
#     /mllc-discovery support tokens, plus the shared
#     metacontract and operations protocol, as Agent Skills under
#     .github/skills/ (each <name>/SKILL.md is invocable as /<name>);
#   - the skills the binding configuration names (nuclear and support) and
#     the ones a support token runs through, read from the shared skills source, under .github/skills/ as well;
#   - the effective constitution's base layer and the agent persona, as
#     always-on custom instructions under .github/instructions/ (each
#     *.instructions.md carries the applyTo frontmatter Copilot uses to
#     attach it to every turn);
#   - the project's binding configuration at .github/mllc-bindings.json,
#     golden rule catalog at .github/mllc-golden-rules.md and
#     local constitution at
#     .github/instructions/mllc-constitution-local.instructions.md.
#
# Run it from the root of the target project:
#
#   bash /path/to/adapters/copilot/bootstrap.sh
#
# It is safe to re-run: it reinstalls the CLIs and overwrites the rendered
# skills and framework-owned instructions with the current version, without
# touching .mllc/ state. The local constitution and the binding
# configuration are project-owned, so they are seeded once and never
# overwritten.
#
# Full behavioral portability to Copilot is deferred: V1 behavior is
# accepted against Kiro as the reference harness, and this adapter
# materializes the surface and verifies activation. The rendered surface
# reaches the core through mllc-core; this adapter ships no behavioral
# wrapper of its own.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)"
MLLC_ROOT="$(cd -- "${SCRIPT_DIR}/../.." >/dev/null 2>&1 && pwd)"
TARGET_DIR="$(pwd)"

install_editable() {
    local path="$1"
    if command -v uv >/dev/null 2>&1; then
        uv pip install --python "$(command -v python3)" -e "${path}"
    else
        python3 -m pip install -e "${path}"
    fi
}

echo "Installing the mllc-core CLI..."
install_editable "${MLLC_ROOT}/core"

echo "Installing the mllc-copilot renderer..."
install_editable "${MLLC_ROOT}/adapters/copilot/wrapper"

echo "Rendering the Copilot surface (skills and instructions) into ${TARGET_DIR}/.github ..."
python3 -m mllc_copilot.provision --source "${MLLC_ROOT}/adapters/copilot" --target "${TARGET_DIR}"

echo "Done. The effective constitution and the agent persona are rendered as .github/instructions, the binding configuration is in place, and /mllc plus the six /mllc-* stage tokens and the /mllc-config and /mllc-discovery support tokens are now invocable as .github/skills in this project."
echo "Note: this is an activation adapter — the surface is rendered and invocable through mllc-core. The skills the bindings name are provisioned under .github/skills; the end-to-end behavioral journey is deferred and V1 behavior is accepted against Kiro."
