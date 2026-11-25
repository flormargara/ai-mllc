#!/usr/bin/env python3
"""Single product version for the five MLLC packages.

    python scripts/release/versioning.py bump 0.1.0a1
    python scripts/release/versioning.py check
    python scripts/release/versioning.py check --tag v0.1.0a1

``bump`` rewrites the ``version`` of ``[project]`` in every package's
``pyproject.toml``. ``check`` fails when the packages do not all declare the
same version, naming each one that differs, and, given ``--tag``, when the
tag is not ``v`` plus that version. Standard library only.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

PACKAGE_PYPROJECTS = (
    "core/pyproject.toml",
    "adapters/kiro/wrapper/pyproject.toml",
    "adapters/cursor/wrapper/pyproject.toml",
    "adapters/copilot/wrapper/pyproject.toml",
    "ui/pyproject.toml",
)

# PEP 440 release X.Y.Z with an optional a/b/rc pre-release segment.
_VERSION = re.compile(r"\d+\.\d+\.\d+(?:(?:a|b|rc)\d+)?")
_PROJECT_TABLE = re.compile(r"^\[project\][ \t]*$", re.MULTILINE)
_NEXT_TABLE = re.compile(r"^\[", re.MULTILINE)
_VERSION_LINE = re.compile(r'^(version[ \t]*=[ \t]*")([^"\n]*)(")', re.MULTILINE)
_TAG_PREFIX = "refs/tags/"


class VersioningError(Exception):
    pass


def is_valid_version(value: str) -> bool:
    return _VERSION.fullmatch(value) is not None


def _project_version_match(text: str, path: Path) -> tuple[int, re.Match[str]]:
    """Locate the ``version`` line inside ``[project]``; return (offset, match)."""
    table = _PROJECT_TABLE.search(text)
    if table is None:
        raise VersioningError(f"{path}: no [project] table")
    start = table.end()
    following = _NEXT_TABLE.search(text, start)
    end = following.start() if following else len(text)
    match = _VERSION_LINE.search(text[start:end])
    if match is None:
        raise VersioningError(f"{path}: no version in [project]")
    return start, match


def read_version(pyproject: Path) -> str:
    try:
        text = pyproject.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise VersioningError(f"{pyproject}: file not found") from None
    return _project_version_match(text, pyproject)[1].group(2)


def write_version(pyproject: Path, version: str) -> None:
    text = pyproject.read_text(encoding="utf-8")
    offset, match = _project_version_match(text, pyproject)
    begin = offset + match.start(2)
    end = offset + match.end(2)
    pyproject.write_text(text[:begin] + version + text[end:], encoding="utf-8")


def bump(root: Path, version: str) -> None:
    if not is_valid_version(version):
        raise VersioningError(
            f"invalid version {version!r}: expected X.Y.Z with an optional "
            "a/b/rc pre-release segment, for example 0.1.0a1"
        )
    paths = [root / rel for rel in PACKAGE_PYPROJECTS]
    for path in paths:  # fail before writing anything if a package is unreadable
        read_version(path)
    for path in paths:
        write_version(path, version)


def check(root: Path, tag: str | None = None) -> str:
    """Return the shared version, or raise naming what is out of line."""
    found = {rel: read_version(root / rel) for rel in PACKAGE_PYPROJECTS}
    expected = Counter(found.values()).most_common(1)[0][0]  # ties: first listed
    differing = [rel for rel, value in found.items() if value != expected]
    if differing:
        detail = "; ".join(f"{rel} declares {found[rel]}" for rel in differing)
        raise VersioningError(
            f"packages disagree on the version (most declare {expected}): {detail}"
        )
    if tag is not None:
        name = tag[len(_TAG_PREFIX):] if tag.startswith(_TAG_PREFIX) else tag
        if name != f"v{expected}":
            raise VersioningError(
                f"tag {tag} does not match the packages' version {expected} "
                f"(expected v{expected})"
            )
    return expected


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="versioning")
    parser.add_argument(
        "--root",
        default=str(Path(__file__).resolve().parents[2]),
        help="repository root (default: this repository)",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    bump_parser = sub.add_parser("bump", help="set the version of all five packages")
    bump_parser.add_argument("version", help="for example 0.1.0a1")
    check_parser = sub.add_parser("check", help="verify the packages agree")
    check_parser.add_argument("--tag", help="also require this tag, for example v0.1.0a1")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    root = Path(args.root)
    try:
        if args.command == "bump":
            bump(root, args.version)
            print(f"All {len(PACKAGE_PYPROJECTS)} packages set to {args.version}")
        else:
            version = check(root, args.tag)
            print(f"All {len(PACKAGE_PYPROJECTS)} packages declare {version}")
    except VersioningError as exc:
        print(f"versioning: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
