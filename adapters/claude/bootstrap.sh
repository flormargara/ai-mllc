#!/usr/bin/env bash
# MLLC bootstrap for the Claude Code adapter.
#
# In a project repo, this installs the mllc-core CLI (the harness-agnostic
# deterministic core the surface talks to) and this adapter's thin renderer
# (mllc-claude), then renders the MLLC delivery surface into Claude Code's
# native primitives:
#
#   - the /mllc router, the seven /mllc-* stage tokens and the /mllc-config
#     and /mllc-discovery support tokens, plus the shared metacontract and operations protocol, as
#     skills under .claude/skills/ (each <name>/SKILL.md is invocable as
#     /<name>);
#   - the nuclear skills that carry each stage's work, read from the repo's
#     shared skills source, into .claude/skills/;
#   - the base constitution and the agent persona as rules under
#     .claude/rules/, which Claude Code loads at the start of every session;
#   - the project's binding configuration at .claude/mllc-bindings.json, the
#     golden rule catalog at .claude/mllc-golden-rules.md and the local
#     constitution at .claude/rules/mllc-constitution-local.md;
#   - the version stamp at .claude/mllc-version.
#
# Before installing anything it checks that python3 is 3.12 or newer and
# that uv or pip is available, and stops with what to fix when either is not.
#
# Run it from the root of the target project, inside the Python environment
# the project uses (mllc-core must be on PATH when Claude Code runs):
#
#   bash /path/to/ai-mllc/adapters/claude/bootstrap.sh
#
# It is safe to re-run: it reinstalls the CLIs and overwrites the rendered
# skills and framework-owned rules with the current version, without
# touching .mllc/ state, and it refreshes the version stamp. The local
# constitution, the golden rule catalog and the binding configuration are
# project-owned, so they are seeded once and never overwritten.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)"
MLLC_ROOT="$(cd -- "${SCRIPT_DIR}/../.." >/dev/null 2>&1 && pwd)"
TARGET_DIR="$(pwd)"

fail() {
    echo "MLLC bootstrap stopped: $1" >&2
    exit 1
}

# Everything below installs into the active Python, so confirm it can before
# touching anything: Python 3.12 or newer, and uv or pip to install with.
check_prerequisites() {
    if ! command -v python3 >/dev/null 2>&1; then
        fail "python3 was not found. Install Python 3.12 or newer (for example: uv python install 3.12), make sure python3 runs it, and run this script again."
    fi
    if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)'; then
        local found
        found="$(python3 -c 'import platform; print(platform.python_version())')"
        fail "MLLC needs Python 3.12 or newer, and python3 here is ${found}. Activate a Python 3.12+ environment (for example: uv venv --python 3.12 && source .venv/bin/activate), or install one, and run this script again."
    fi
    if ! command -v uv >/dev/null 2>&1 && ! python3 -m pip --version >/dev/null 2>&1; then
        fail "neither uv nor pip is available to install with. Install uv (https://docs.astral.sh/uv/) or add pip to this Python (python3 -m ensurepip --upgrade), and run this script again."
    fi
}

install_editable() {
    local path="$1"
    if command -v uv >/dev/null 2>&1; then
        uv pip install --python "$(command -v python3)" -e "${path}"
    else
        python3 -m pip install -e "${path}"
    fi
}

check_prerequisites

echo "Installing the mllc-core CLI..."
install_editable "${MLLC_ROOT}/core"

echo "Installing the mllc-claude renderer..."
install_editable "${MLLC_ROOT}/adapters/claude/wrapper"

echo "Rendering the Claude Code surface (skills and rules) into ${TARGET_DIR}/.claude ..."
python3 -m mllc_claude.provision --source "${MLLC_ROOT}/adapters/claude" --shared-skills "${MLLC_ROOT}/skills" --target "${TARGET_DIR}"

echo "Done. Open this project in Claude Code: the rules under .claude/rules load every session, and /mllc, the seven /mllc-* stage tokens, /mllc-config and /mllc-discovery are invocable. Fill in .claude/rules/mllc-constitution-local.md for this project."
