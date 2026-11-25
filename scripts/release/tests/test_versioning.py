import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import versioning  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[3]


def _make_repo(root: Path, version: str = "0.1.0") -> Path:
    for rel in versioning.PACKAGE_PYPROJECTS:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            '[project]\nname = "pkg"\n'
            f'version = "{version}"\n'
            'description = "version = \\"9.9.9\\""\n'
            "\n[tool.other]\nversion = \"7.7.7\"\n",
            encoding="utf-8",
        )
    return root


def _versions(root: Path) -> set[str]:
    return {
        versioning.read_version(root / rel) for rel in versioning.PACKAGE_PYPROJECTS
    }


def test_the_five_packages_are_covered():
    assert sorted(versioning.PACKAGE_PYPROJECTS) == [
        "adapters/copilot/wrapper/pyproject.toml",
        "adapters/cursor/wrapper/pyproject.toml",
        "adapters/kiro/wrapper/pyproject.toml",
        "core/pyproject.toml",
        "ui/pyproject.toml",
    ]


def test_bump_sets_a_prerelease_version_in_all_five_packages(tmp_path):
    _make_repo(tmp_path)

    assert versioning.main(["--root", str(tmp_path), "bump", "0.1.0a1"]) == 0

    assert _versions(tmp_path) == {"0.1.0a1"}


def test_bump_only_touches_the_project_version_line(tmp_path):
    _make_repo(tmp_path)
    before = (tmp_path / "core/pyproject.toml").read_text(encoding="utf-8")

    versioning.main(["--root", str(tmp_path), "bump", "0.2.0"])

    after = (tmp_path / "core/pyproject.toml").read_text(encoding="utf-8")
    assert after == before.replace('version = "0.1.0"', 'version = "0.2.0"', 1)


@pytest.mark.parametrize("bad", ["", "1", "1.0", "v0.1.0a1", "0.1.0-alpha", "0.1.0a", "x.y.z"])
def test_bump_rejects_an_invalid_version_and_changes_nothing(tmp_path, capsys, bad):
    _make_repo(tmp_path)

    assert versioning.main(["--root", str(tmp_path), "bump", bad]) != 0

    assert _versions(tmp_path) == {"0.1.0"}
    assert bad in capsys.readouterr().err or bad == ""


def test_check_passes_when_all_packages_agree(tmp_path, capsys):
    _make_repo(tmp_path, "0.1.0a1")

    assert versioning.main(["--root", str(tmp_path), "check"]) == 0
    assert "0.1.0a1" in capsys.readouterr().out


def test_check_fails_naming_the_one_misaligned_package(tmp_path, capsys):
    _make_repo(tmp_path, "0.1.0a1")
    (tmp_path / "ui/pyproject.toml").write_text(
        '[project]\nname = "mllc-ui"\nversion = "0.1.0"\n',
        encoding="utf-8",
    )

    assert versioning.main(["--root", str(tmp_path), "check"]) != 0

    err = capsys.readouterr().err
    assert "ui/pyproject.toml" in err
    assert "core/pyproject.toml" not in err


def test_check_names_core_when_core_is_the_one_that_differs(tmp_path, capsys):
    _make_repo(tmp_path, "0.1.0a1")
    (tmp_path / "core/pyproject.toml").write_text(
        '[project]\nname = "mllc-core"\nversion = "0.1.0"\n',
        encoding="utf-8",
    )

    assert versioning.main(["--root", str(tmp_path), "check"]) != 0

    err = capsys.readouterr().err
    assert "core/pyproject.toml" in err
    assert "ui/pyproject.toml" not in err


def test_check_accepts_a_matching_tag(tmp_path):
    _make_repo(tmp_path, "0.1.0a1")

    assert versioning.main(["--root", str(tmp_path), "check", "--tag", "v0.1.0a1"]) == 0


def test_check_rejects_a_tag_that_differs(tmp_path, capsys):
    _make_repo(tmp_path, "0.1.0a1")

    assert versioning.main(["--root", str(tmp_path), "check", "--tag", "v0.1.0a2"]) != 0
    assert "v0.1.0a2" in capsys.readouterr().err


def test_check_rejects_a_tag_without_the_v_prefix(tmp_path):
    _make_repo(tmp_path, "0.1.0a1")

    assert versioning.main(["--root", str(tmp_path), "check", "--tag", "0.1.0a1"]) != 0


def test_check_accepts_refs_tags_form(tmp_path):
    _make_repo(tmp_path, "0.1.0a1")

    assert (
        versioning.main(
            ["--root", str(tmp_path), "check", "--tag", "refs/tags/v0.1.0a1"]
        )
        == 0
    )


def test_missing_pyproject_is_an_error_naming_the_file(tmp_path, capsys):
    _make_repo(tmp_path)
    (tmp_path / "core/pyproject.toml").unlink()

    assert versioning.main(["--root", str(tmp_path), "check"]) != 0
    assert "core/pyproject.toml" in capsys.readouterr().err


def test_this_repository_is_consistent():
    assert versioning.main(["--root", str(REPO_ROOT), "check"]) == 0
