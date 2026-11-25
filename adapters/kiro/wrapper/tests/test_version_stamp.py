"""The version stamp: the installed product version, left in the surface.

Provisioning writes the product version into the project's Kiro surface folder
so the ``/mllc`` router can notice when the rendered surface and the core have
drifted apart. The stamp holds the version number and nothing else.
"""

from __future__ import annotations

import re
from importlib.metadata import version
from pathlib import Path

from mllc_kiro.provision import (
    KIRO_BINDINGS_PATH,
    KIRO_LOCAL_CONSTITUTION_PATH,
    KIRO_VERSION_STAMP_PATH,
    main,
    provision_version_stamp,
)

ADAPTER_DIR = Path(__file__).resolve().parents[2]
ROUTER = ADAPTER_DIR / "steering" / "mllc.md"


def test_the_stamp_lives_in_the_kiro_surface_folder() -> None:
    assert KIRO_VERSION_STAMP_PATH == ".kiro/mllc-version"


def test_the_stamp_holds_only_the_version_number(tmp_path: Path) -> None:
    path = provision_version_stamp(tmp_path, "0.4.2")

    assert path == tmp_path / KIRO_VERSION_STAMP_PATH
    assert path.read_text(encoding="utf-8").strip() == "0.4.2"


def test_the_stamp_defaults_to_the_installed_version(tmp_path: Path) -> None:
    path = provision_version_stamp(tmp_path)

    assert path.read_text(encoding="utf-8").strip() == version("mllc-kiro")


def test_activation_stamps_the_installed_version_and_shows_it(
    adapter_dir: Path, project: Path, capsys
) -> None:
    main(["--source", str(adapter_dir), "--target", str(project)])

    stamp = (project / KIRO_VERSION_STAMP_PATH).read_text(encoding="utf-8")
    assert stamp.strip() == version("mllc-kiro")
    assert version("mllc-kiro") in capsys.readouterr().out


def test_rerunning_refreshes_the_stamp_and_leaves_project_owned_files(
    adapter_dir: Path, project: Path
) -> None:
    main(["--source", str(adapter_dir), "--target", str(project)])
    (project / KIRO_VERSION_STAMP_PATH).write_text("0.0.1\n", encoding="utf-8")
    (project / KIRO_BINDINGS_PATH).write_text('{"mine": true}', encoding="utf-8")
    (project / KIRO_LOCAL_CONSTITUTION_PATH).write_text("# mine\n", encoding="utf-8")
    state = project / ".mllc" / "journal" / "000001-initiative_created.json"
    state.parent.mkdir(parents=True)
    state.write_text("{}", encoding="utf-8")

    main(["--source", str(adapter_dir), "--target", str(project)])

    stamp = (project / KIRO_VERSION_STAMP_PATH).read_text(encoding="utf-8")
    assert stamp.strip() == version("mllc-kiro")
    assert (project / KIRO_BINDINGS_PATH).read_text(encoding="utf-8") == '{"mine": true}'
    assert (project / KIRO_LOCAL_CONSTITUTION_PATH).read_text(encoding="utf-8") == "# mine\n"
    assert state.read_text(encoding="utf-8") == "{}"


def test_the_router_compares_the_core_version_with_the_stamp() -> None:
    text = ROUTER.read_text(encoding="utf-8")

    assert "mllc-core --version" in text
    assert KIRO_VERSION_STAMP_PATH in text
    assert "bootstrap" in text


def test_the_router_stays_silent_when_the_versions_match() -> None:
    text = ROUTER.read_text(encoding="utf-8")

    assert re.search(r"(equal|match)[^.\n]*(say nothing|silent)", text, re.I)


def test_the_router_text_carries_no_development_provenance() -> None:
    text = ROUTER.read_text(encoding="utf-8")

    assert not re.search(r"\bADR\b|ADR-\d|#\d+|\balpha\b|\bticket\b", text, re.I)
