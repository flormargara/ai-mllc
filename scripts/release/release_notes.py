#!/usr/bin/env python3
"""Release notes and pre-release flag for a version tag.

    python scripts/release/release_notes.py --tag v0.1.0a1 --notes-file notes.md

Reads ``CHANGELOG.md``, writes the section of the tagged version to
``--notes-file`` and prints ``prerelease=true`` or ``prerelease=false`` (the
``key=value`` form a workflow appends to ``$GITHUB_OUTPUT``). Fails, writing
nothing, when the tag is not ``v`` plus a version, when the changelog has no
section for that version, or when the section is empty. A version is a
pre-release when it carries an ``a``, ``b`` or ``rc`` segment. Standard
library only.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from versioning import is_valid_version

_TAG_PREFIX = "refs/tags/"
_PRERELEASE = re.compile(r"\d+\.\d+\.\d+(?:a|b|rc)\d+")
_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_SECTION_HEADING = re.compile(r"^## (?!#)(.*)$")
_DEFAULT_CHANGELOG = Path(__file__).resolve().parents[2] / "CHANGELOG.md"


class ReleaseNotesError(Exception):
    pass


def version_from_tag(tag: str) -> str:
    """``v0.1.0a1`` (or ``refs/tags/v0.1.0a1``) -> ``0.1.0a1``."""
    name = tag[len(_TAG_PREFIX):] if tag.startswith(_TAG_PREFIX) else tag
    if name.startswith("v") and is_valid_version(name[1:]):
        return name[1:]
    raise ReleaseNotesError(
        f"tag {tag!r} is not 'v' plus a version such as v0.1.0a1"
    )


def is_prerelease(version: str) -> bool:
    return _PRERELEASE.fullmatch(version) is not None


def _heading_version(title: str) -> str:
    """``[0.1.0a1] - 2026-01-01`` / ``0.1.0a1`` -> ``0.1.0a1``."""
    token = title.strip().split(" ", 1)[0]
    return token.removeprefix("[").removesuffix("]")


def extract_notes(changelog: str, version: str) -> str:
    """Return the body of the ``## <version>`` section of the changelog."""
    if not is_valid_version(version):
        raise ReleaseNotesError(
            f"invalid version {version!r}: expected X.Y.Z with an optional "
            "a/b/rc pre-release segment, for example 0.1.0a1"
        )
    lines = _COMMENT.sub("", changelog).splitlines()
    body: list[str] | None = None
    for line in lines:
        heading = _SECTION_HEADING.match(line)
        if heading:
            if body is not None:
                break
            if _heading_version(heading.group(1)) == version:
                body = []
        elif body is not None:
            body.append(line)
    if body is None:
        raise ReleaseNotesError(f"CHANGELOG.md has no section for version {version}")
    text = "\n".join(body).strip()
    if not text:
        raise ReleaseNotesError(f"the CHANGELOG.md section for {version} is empty")
    return text + "\n"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="release_notes")
    parser.add_argument("--tag", required=True, help="for example v0.1.0a1")
    parser.add_argument("--notes-file", required=True, help="where to write the notes")
    parser.add_argument(
        "--changelog",
        default=str(_DEFAULT_CHANGELOG),
        help="changelog to read (default: CHANGELOG.md at the repository root)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        version = version_from_tag(args.tag)
        try:
            changelog = Path(args.changelog).read_text(encoding="utf-8")
        except FileNotFoundError:
            raise ReleaseNotesError(f"{args.changelog}: file not found") from None
        notes = extract_notes(changelog, version)
    except ReleaseNotesError as exc:
        print(f"release_notes: {exc}", file=sys.stderr)
        return 1
    Path(args.notes_file).write_text(notes, encoding="utf-8")
    print(f"prerelease={'true' if is_prerelease(version) else 'false'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
