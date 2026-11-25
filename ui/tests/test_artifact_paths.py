"""Artifact paths resolve only inside the project root."""

from __future__ import annotations

from pathlib import Path

import pytest

from mllc_ui.artifact_paths import UnsafePath, project_root_of, resolve_inside


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    (root / "mllc-artifacts" / "intake").mkdir(parents=True)
    (root / "mllc-artifacts" / "intake" / "brief.md").write_text("# Brief", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("top secret", encoding="utf-8")
    return root


def test_a_relative_path_inside_the_root_resolves_to_the_file(project: Path) -> None:
    resolved = resolve_inside(project, "mllc-artifacts/intake/brief.md")
    assert resolved == (project / "mllc-artifacts" / "intake" / "brief.md").resolve()


def test_a_path_that_does_not_exist_still_resolves_inside_the_root(project: Path) -> None:
    resolved = resolve_inside(project, "mllc-artifacts/intake/missing.md")
    assert resolved == (project / "mllc-artifacts" / "intake" / "missing.md").resolve()
    assert not resolved.exists()


@pytest.mark.parametrize(
    "raw",
    [
        "../secret.txt",
        "mllc-artifacts/../../secret.txt",
        "mllc-artifacts/intake/../../../secret.txt",
        "..",
        "./../secret.txt",
        # even a `..` that would stay inside is refused: references are literal paths
        "mllc-artifacts/intake/../intake/brief.md",
        "..\\secret.txt",
        "mllc-artifacts\\..\\..\\secret.txt",
    ],
)
def test_parent_segments_are_rejected(project: Path, raw: str) -> None:
    with pytest.raises(UnsafePath):
        resolve_inside(project, raw)


@pytest.mark.parametrize(
    "raw",
    ["/etc/passwd", "/", "//server/share/file.txt", "C:\\Windows\\win.ini", "C:/Windows/win.ini", "\\\\host\\share"],
)
def test_absolute_paths_are_rejected(project: Path, raw: str) -> None:
    with pytest.raises(UnsafePath):
        resolve_inside(project, raw)


def test_an_absolute_path_is_rejected_even_when_it_points_inside_the_root(project: Path) -> None:
    inside = str((project / "mllc-artifacts" / "intake" / "brief.md").resolve())
    with pytest.raises(UnsafePath):
        resolve_inside(project, inside)


@pytest.mark.parametrize(
    "raw",
    [
        "mllc-artifacts\\intake\\brief.md",  # a Windows-style separator, even without `..`
        "brief\\.md",
        "mllc-artifacts/intake\\brief.md",
        "a\\",
    ],
)
def test_backslashes_are_rejected_like_parent_segments(project: Path, raw: str) -> None:
    with pytest.raises(UnsafePath):
        resolve_inside(project, raw)


@pytest.mark.parametrize("raw", ["", "   ", ".", "./", "a\x00b.md", "~/notes.md"])
def test_empty_dot_nul_and_home_shortcuts_are_rejected(project: Path, raw: str) -> None:
    with pytest.raises(UnsafePath):
        resolve_inside(project, raw)


@pytest.mark.parametrize("raw", [None, 3, 1.5, ["a.md"], {"path": "a.md"}, b"a.md", True])
def test_non_string_paths_are_rejected(project: Path, raw: object) -> None:
    with pytest.raises(UnsafePath):
        resolve_inside(project, raw)


def test_a_symlink_to_a_file_outside_the_root_is_rejected(project: Path, tmp_path: Path) -> None:
    link = project / "mllc-artifacts" / "intake" / "link.txt"
    link.symlink_to(tmp_path / "secret.txt")
    with pytest.raises(UnsafePath):
        resolve_inside(project, "mllc-artifacts/intake/link.txt")


def test_a_path_through_a_symlinked_directory_outside_the_root_is_rejected(project: Path, tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "data.txt").write_text("x", encoding="utf-8")
    (project / "mllc-artifacts" / "linked").symlink_to(outside, target_is_directory=True)
    with pytest.raises(UnsafePath):
        resolve_inside(project, "mllc-artifacts/linked/data.txt")


def test_a_dangling_symlink_pointing_outside_is_rejected(project: Path, tmp_path: Path) -> None:
    (project / "mllc-artifacts" / "intake" / "dangling.txt").symlink_to(tmp_path / "not-there.txt")
    with pytest.raises(UnsafePath):
        resolve_inside(project, "mllc-artifacts/intake/dangling.txt")


def test_a_symlink_that_stays_inside_the_root_is_accepted(project: Path) -> None:
    link = project / "mllc-artifacts" / "intake" / "alias.md"
    link.symlink_to(project / "mllc-artifacts" / "intake" / "brief.md")
    resolved = resolve_inside(project, "mllc-artifacts/intake/alias.md")
    assert resolved == (project / "mllc-artifacts" / "intake" / "brief.md").resolve()


def test_a_symlink_loop_is_rejected_without_hanging(project: Path) -> None:
    loop = project / "mllc-artifacts" / "intake" / "loop.md"
    loop.symlink_to(loop.name)
    with pytest.raises(UnsafePath):
        resolve_inside(project, "mllc-artifacts/intake/loop.md")


def test_the_project_root_is_the_directory_that_holds_the_mllc_root(tmp_path: Path) -> None:
    assert project_root_of(tmp_path / "p" / ".mllc") == (tmp_path / "p").resolve()


def test_a_relative_mllc_root_resolves_against_the_working_directory(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    assert project_root_of(Path(".mllc")) == tmp_path.resolve()
    assert project_root_of(Path("sub") / ".mllc") == (tmp_path / "sub").resolve()
