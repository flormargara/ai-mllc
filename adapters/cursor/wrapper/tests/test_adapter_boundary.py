"""The adapter boundary, from the Cursor side.

The Cursor adapter is MLLC-owned, unidirectional, and carries a fallback,
with no reverse dependency and no harness-proprietary capability leaking
into the core:

* It renders the surface and reaches canonical state only through the
  harness-agnostic ``mllc-core`` CLI — the fallback every adapter shares.
  It ships no behavioral wrapper and imports nothing from the core.
* The core knows nothing of Cursor: no ``.cursor`` paths, no ``.mdc`` rules,
  no skills layout. Cursor's native primitives live entirely in this adapter.
* The adapter does not couple to a sibling adapter: the rendered surface
  names ``mllc-core``, never Kiro's ``mllc-kiro`` wrapper.
"""

from __future__ import annotations

from pathlib import Path

ADAPTER_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = Path(__file__).resolve().parents[4]
CURSOR_WRAPPER_SRC = ADAPTER_DIR / "wrapper" / "src" / "mllc_cursor"
CORE_SRC = REPO_ROOT / "core" / "src" / "mllc_core"

# The surface's logical tokens: the /mllc router, the seven /mllc-* stage
# tokens, and the /mllc-issue, /mllc-config and /mllc-discovery support
# tokens. Each is a skill whose work reaches canonical state through mllc-core.
TOKEN_SKILLS = (
    "mllc",
    "mllc-intake",
    "mllc-understand",
    "mllc-observe",
    "mllc-features",
    "mllc-dataset",
    "mllc-model",
    "mllc-deploy",
    "mllc-issue",
    "mllc-config",
    "mllc-discovery",
)


def _python_sources(root: Path) -> list[Path]:
    return sorted(root.rglob("*.py"))


def _surface_files() -> list[Path]:
    return sorted(
        [*(ADAPTER_DIR / "skills").glob("*/SKILL.md"), *(ADAPTER_DIR / "rules").glob("*.mdc")]
    )


def test_the_adapter_imports_nothing_from_the_core() -> None:
    # No reverse dependency and no Python coupling: provisioning is pure
    # file materialization, so the renderer never imports the core.
    for source in _python_sources(CURSOR_WRAPPER_SRC):
        text = source.read_text(encoding="utf-8")
        assert "import mllc_core" not in text, source
        assert "from mllc_core" not in text, source


def test_the_adapter_declares_no_runtime_dependency_on_the_core() -> None:
    pyproject = (ADAPTER_DIR / "wrapper" / "pyproject.toml").read_text(encoding="utf-8")
    # The dependency list is empty: the core is installed alongside by the
    # bootstrap and reached as a CLI, never resolved as a package dep. A
    # declared dependency would be a quoted requirement string; prose
    # mentions of mllc-core in the description are not dependencies.
    assert "dependencies = []" in pyproject
    assert '"mllc-core' not in pyproject


def test_the_core_knows_nothing_of_cursor() -> None:
    # No harness-proprietary capability in the core: Cursor's native
    # primitives (its skill/rule layout) appear nowhere in the core.
    assert CORE_SRC.is_dir(), f"expected the core at {CORE_SRC}"
    for source in _python_sources(CORE_SRC):
        text = source.read_text(encoding="utf-8").lower()
        assert ".cursor" not in text, source
        assert ".mdc" not in text, source
        assert "mllc_cursor" not in text, source


def test_the_rendered_surface_reaches_the_core_through_mllc_core() -> None:
    # Every surface skill that performs a state operation names the mllc-core
    # CLI — the shared fallback — so there is one path to canonical state. The
    # router and the seven stage tokens each issue mllc-core calls.
    for name in TOKEN_SKILLS:
        skill_md = ADAPTER_DIR / "skills" / name / "SKILL.md"
        assert skill_md.is_file(), f"missing surface skill {name}"
        assert "mllc-core " in skill_md.read_text(encoding="utf-8"), (
            f"{name} does not reach the core through mllc-core"
        )


def test_the_surface_does_not_couple_to_a_sibling_adapter() -> None:
    # The Cursor surface never names Kiro's wrapper command: adapters are
    # siblings over the same core, not layered on one another.
    for surface_file in _surface_files():
        text = surface_file.read_text(encoding="utf-8")
        assert "mllc-kiro" not in text, surface_file
