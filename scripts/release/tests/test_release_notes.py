import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import release_notes  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[3]

CHANGELOG = """\
# Changelog

Intro text.

<!-- ## X.Y.Z
### Agregado
- template line, not a release
-->

## 0.2.0

### Agregado
- second thing

## [0.1.0a1] - 2026-01-01

### Qué probar
- try the first thing

### Agregado
- first thing

## 0.1.0a10

### Agregado
- a different version whose number starts like 0.1.0a1
"""


def test_notes_are_the_section_of_that_version_only():
    notes = release_notes.extract_notes(CHANGELOG, "0.1.0a1")
    assert notes == (
        "### Qué probar\n- try the first thing\n\n### Agregado\n- first thing\n"
    )


def test_notes_of_the_last_section_run_to_the_end_of_the_file():
    notes = release_notes.extract_notes(CHANGELOG, "0.1.0a10")
    assert notes == (
        "### Agregado\n- a different version whose number starts like 0.1.0a1\n"
    )


def test_heading_may_be_bare_or_bracketed_with_or_without_date():
    assert "second thing" in release_notes.extract_notes(CHANGELOG, "0.2.0")
    assert "first thing" in release_notes.extract_notes(CHANGELOG, "0.1.0a1")


def test_a_version_without_a_section_fails_naming_the_version():
    with pytest.raises(release_notes.ReleaseNotesError, match="0.3.0"):
        release_notes.extract_notes(CHANGELOG, "0.3.0")


def test_a_template_heading_inside_a_comment_is_not_a_section():
    with pytest.raises(release_notes.ReleaseNotesError):
        release_notes.extract_notes(CHANGELOG, "X.Y.Z")


def test_a_section_with_no_content_fails():
    text = "# Changelog\n\n## 0.1.0a1\n\n## 0.1.0\n\n- something\n"
    with pytest.raises(release_notes.ReleaseNotesError, match="empty"):
        release_notes.extract_notes(text, "0.1.0a1")


def test_an_invalid_version_is_rejected():
    with pytest.raises(release_notes.ReleaseNotesError, match="invalid version"):
        release_notes.extract_notes(CHANGELOG, "0.1")


@pytest.mark.parametrize(
    "version", ["0.1.0a1", "0.1.0b2", "0.1.0rc1", "1.0.0a12", "1.0.0rc10"]
)
def test_alpha_beta_and_rc_versions_are_prereleases(version):
    assert release_notes.is_prerelease(version) is True


@pytest.mark.parametrize("version", ["0.1.0", "1.0.0", "1.2.3", "10.20.30"])
def test_plain_versions_are_not_prereleases(version):
    assert release_notes.is_prerelease(version) is False


def test_version_from_tag_strips_the_v_and_the_refs_prefix():
    assert release_notes.version_from_tag("v0.1.0a1") == "0.1.0a1"
    assert release_notes.version_from_tag("refs/tags/v0.1.0a1") == "0.1.0a1"


@pytest.mark.parametrize("tag", ["0.1.0a1", "v0.1", "vfoo", "release-1"])
def test_a_tag_that_is_not_v_plus_a_version_is_rejected(tag):
    with pytest.raises(release_notes.ReleaseNotesError, match="tag"):
        release_notes.version_from_tag(tag)


def test_cli_writes_notes_and_reports_prerelease(tmp_path, capsys):
    changelog = tmp_path / "CHANGELOG.md"
    changelog.write_text(CHANGELOG, encoding="utf-8")
    out = tmp_path / "notes.md"
    code = release_notes.main(
        ["--changelog", str(changelog), "--tag", "v0.1.0a1", "--notes-file", str(out)]
    )
    assert code == 0
    assert "first thing" in out.read_text(encoding="utf-8")
    assert capsys.readouterr().out.strip() == "prerelease=true"


def test_cli_reports_a_stable_version_as_not_prerelease(tmp_path, capsys):
    changelog = tmp_path / "CHANGELOG.md"
    changelog.write_text(CHANGELOG, encoding="utf-8")
    out = tmp_path / "notes.md"
    code = release_notes.main(
        ["--changelog", str(changelog), "--tag", "v0.2.0", "--notes-file", str(out)]
    )
    assert code == 0
    assert capsys.readouterr().out.strip() == "prerelease=false"


def test_cli_fails_without_writing_notes_when_the_section_is_missing(tmp_path, capsys):
    changelog = tmp_path / "CHANGELOG.md"
    changelog.write_text(CHANGELOG, encoding="utf-8")
    out = tmp_path / "notes.md"
    code = release_notes.main(
        ["--changelog", str(changelog), "--tag", "v0.3.0", "--notes-file", str(out)]
    )
    assert code == 1
    assert not out.exists()
    assert "0.3.0" in capsys.readouterr().err


def test_cli_fails_when_the_changelog_file_is_missing(tmp_path, capsys):
    code = release_notes.main(
        [
            "--changelog", str(tmp_path / "nope.md"),
            "--tag", "v0.1.0a1",
            "--notes-file", str(tmp_path / "notes.md"),
        ]
    )
    assert code == 1
    assert "nope.md" in capsys.readouterr().err


def test_the_repository_changelog_has_the_first_release_with_what_to_test():
    notes = release_notes.extract_notes((REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), "0.1.0a1")
    assert "### Qué probar" in notes
    assert "### Agregado" in notes
