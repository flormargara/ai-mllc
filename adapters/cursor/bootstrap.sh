#!/usr/bin/env bash
# MLLC bootstrap for the Cursor adapter.
#
# In a clean project repo, this installs the mllc-core CLI (the
# harness-agnostic deterministic core the surface talks to) and this
# adapter's thin renderer (mllc-cursor), then renders the MLLC delivery
# surface into Cursor's native primitives so it becomes invocable:
#
#   - the /mllc router, the seven /mllc-* stage tokens, and the /mllc-issue,
#     /mllc-config and /mllc-discovery support tokens (with the report destination read from
#     adapters/issue-destination.json), plus the shared metacontract and
#     operations protocol, as Agent Skills under .cursor/skills/ (each
#     <name>/SKILL.md is invocable as /<name>);
#   - the nuclear skills that carry each stage's work — the same set Kiro
#     provisions, read from the repo's shared skills source — into
#     .cursor/skills/;
#   - the effective constitution's base layer and the agent persona, as
#     always-on rules under .cursor/rules/ (each .mdc carries the
#     alwaysApply frontmatter Cursor uses to attach it to every turn);
#   - the project's binding configuration at .cursor/mllc-bindings.json,
#     golden rule catalog at .cursor/mllc-golden-rules.md and
#     local constitution at
#     .cursor/rules/mllc-constitution-local.mdc;
#   - the version stamp at .cursor/mllc-version: the installed MLLC version
#     and nothing else, which /mllc compares with the core's version.
#
# Before installing anything it checks that python3 is 3.12 or newer and
# that uv or pip is available, and stops with what to fix when either is not.
#
# Run it from the root of the target project:
#
#   bash /path/to/adapters/cursor/bootstrap.sh
#
# It is safe to re-run: it reinstalls the CLIs and overwrites the rendered
# skills and framework-owned rules with the current version, without
# touching .mllc/ state, and it refreshes the version stamp. The local
# constitution and the binding configuration are project-owned, so they are
# seeded once and never overwritten.
#
# The rendered surface reaches the core through mllc-core; this adapter
# ships no behavioral wrapper of its own.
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

echo "Installing the mllc-cursor renderer..."
install_editable "${MLLC_ROOT}/adapters/cursor/wrapper"

echo "Rendering the Cursor surface (skills and rules) into ${TARGET_DIR}/.cursor ..."
python3 -m mllc_cursor.provision --source "${MLLC_ROOT}/adapters/cursor" --shared-skills "${MLLC_ROOT}/skills" --target "${TARGET_DIR}"

echo "Done. The effective constitution and the agent persona are rendered as .cursor/rules, the surface and the nuclear skills are provisioned as .cursor/skills, the binding configuration and local constitution are in place, and /mllc plus the seven /mllc-* stage tokens and the /mllc-issue, /mllc-config and /mllc-discovery support tokens are now invocable in this project."
