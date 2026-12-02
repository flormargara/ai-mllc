#!/usr/bin/env bash
# MLLC bootstrap for the Kiro adapter (shared by the Kiro IDE and the Kiro
# CLI, which are the same harness).
#
# In a clean project repo, this installs the mllc-core CLI and its thin
# Kiro wrapper (mllc-kiro), then renders the Kiro surface so it becomes
# invocable:
#
#   - the effective constitution, the stage metacontract, the seven
#     /mllc-* stage tokens plus the /mllc router, and the /mllc-issue,
#     /mllc-config and /mllc-discovery support tokens (with the report destination read from
#     adapters/issue-destination.json), under .kiro/steering/;
#   - the MLLC agent, under .kiro/agents/;
#   - the MLLC skills, under .kiro/skills/ — the nuclear skills from the
#     repo's shared skills source and the adapter's own surface skills —
#     and the project's binding configuration at .kiro/mllc-bindings.json
#     and golden rule catalog at .kiro/mllc-golden-rules.md;
#   - the project's local constitution at
#     .kiro/steering/mllc-constitution-local.md;
#   - the version stamp at .kiro/mllc-version: the installed MLLC version
#     and nothing else, which /mllc compares with the core's version.
#
# Before installing anything it checks that python3 is 3.12 or newer and
# that uv or pip is available, and stops with what to fix when either is not.
#
# The surface rendering lives in mllc_kiro.provision — the single authority
# the activation smoke also drives — so the installed step and the tested
# step cannot drift. This script only installs the CLIs and invokes it.
#
# Run it from the root of the target project:
#
#   bash /path/to/adapters/kiro/bootstrap.sh
#
# It is safe to re-run: it reinstalls the CLIs and overwrites the rendered
# steering, agent, and skill files with the current version, without
# touching .mllc/ state, and it refreshes the version stamp. The local
# constitution and the binding configuration are project-owned, so they are
# seeded once and never overwritten.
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

echo "Installing the mllc-kiro wrapper..."
install_editable "${MLLC_ROOT}/adapters/kiro/wrapper"

echo "Rendering the Kiro surface (steering, agent, skills) into ${TARGET_DIR}/.kiro ..."
python3 -m mllc_kiro.provision --source "${MLLC_ROOT}/adapters/kiro" --shared-skills "${MLLC_ROOT}/skills" --target "${TARGET_DIR}"

echo "Done. The effective constitution is loaded, the MLLC agent and skills are provisioned, the binding configuration and local constitution are in place, and /mllc plus the seven /mllc-* stage tokens and the /mllc-issue, /mllc-config and /mllc-discovery support tokens are now invocable in this project."
