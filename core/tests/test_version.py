import shutil
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path

import pytest

import mllc_core
from mllc_core.cli import main

PACKAGE_DIR = Path(mllc_core.__file__).resolve().parent


def _run_version(src_dir: Path) -> str:
    """Run ``mllc-core --version`` with the package imported from ``src_dir``."""
    result = subprocess.run(
        [sys.executable, "-c", "from mllc_core.cli import main; main(['--version'])"],
        env={"PYTHONPATH": str(src_dir), "PATH": ""},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def _pyproject(version_value: str) -> str:
    return (
        "[project]\n"
        'name = "mllc-core"\n'
        f'version = "{version_value}"\n'
        "\n[project.scripts]\n"
        'mllc-core = "mllc_core.cli:main"\n'
    )


def test_version_flag_reports_the_running_version(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main(["--version"])

    assert exit_info.value.code == 0
    assert capsys.readouterr().out.strip() == f"mllc-core {version('mllc-core')}"


def test_from_a_checkout_the_version_follows_the_pyproject_without_reinstalling(tmp_path):
    checkout = tmp_path / "core"
    shutil.copytree(PACKAGE_DIR, checkout / "src" / "mllc_core")
    pyproject = checkout / "pyproject.toml"

    pyproject.write_text(_pyproject("7.0.0a1"), encoding="utf-8")
    assert _run_version(checkout / "src") == "mllc-core 7.0.0a1"

    pyproject.write_text(_pyproject("7.1.0"), encoding="utf-8")
    assert _run_version(checkout / "src") == "mllc-core 7.1.0"


def test_without_a_checkout_pyproject_the_version_comes_from_the_installed_metadata(tmp_path):
    site = tmp_path / "lib" / "site-packages"
    shutil.copytree(PACKAGE_DIR, site / "mllc_core")

    assert _run_version(site) == f"mllc-core {version('mllc-core')}"


def test_a_foreign_pyproject_next_to_the_package_is_ignored(tmp_path):
    other = tmp_path / "other"
    shutil.copytree(PACKAGE_DIR, other / "src" / "mllc_core")
    (other / "pyproject.toml").write_text(
        '[project]\nname = "something-else"\nversion = "3.3.3"\n', encoding="utf-8"
    )

    assert _run_version(other / "src") == f"mllc-core {version('mllc-core')}"
