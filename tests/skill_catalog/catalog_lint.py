"""Lint of the shared skill catalog.

`lint_catalog(skills_root)` scans every markdown file under each skill folder
and returns the violations. `lint_bindings(skills_root, sources)` checks the
reference bindings against the catalog. Each violation names the file and the
rule; no rule has an exception list.

Rules:
  absolute-path        machine-specific absolute paths (`/home/...`,
                       `/Users/...`, `/root/...`, drive letters). Container
                       paths such as `/opt/ml/...` and home-relative `~/...`
                       are not flagged.
  broken-link          relative markdown links whose target does not exist.
                       Fenced code blocks, URLs, anchors and `<placeholder>`
                       targets are not links.
  forbidden-mention    mentions of the `model_dev` cycle, `model-dev-scaffold`,
                       `attachments/`, or "the next skill is". Skills in
                       VERBATIM_SKILLS are exempt from this rule only.
  missing-bound-skill  a reference binding (the core defaults and each
                       `adapters/*/bindings.json`) names a nuclear or support
                       skill that has no `SKILL.md` under the shared source.
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path


ABSOLUTE_PATH = "absolute-path"
BROKEN_LINK = "broken-link"
FORBIDDEN_MENTION = "forbidden-mention"
MISSING_BOUND_SKILL = "missing-bound-skill"

# Copies synced verbatim from upstream: exempt from `forbidden-mention` only.
VERBATIM_SKILLS = frozenset({"athena-lake-explorer", "s3-persistence-explorer"})

CORE_BINDINGS_FILE = "core/src/mllc_core/bindings.py"
HARNESSES = ("kiro", "cursor", "copilot")

ABSOLUTE_PATH_RE = re.compile(
    r"(?<![\w.:/~-])/(?:home|Users|root)/[^\s`\"')\]>]+"
    r"|(?<![\w])[A-Za-z]:\\[\w.\\-]+"
)
LINK_RE = re.compile(r"\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
FENCE_RE = re.compile(r"^\s*(```|~~~)")
MENTION_RES = [
    re.compile(r"model_dev"),
    re.compile(r"model-dev-scaffold"),
    re.compile(r"attachments/"),
    re.compile(r"el pr[óo]ximo skill es", re.IGNORECASE),
    re.compile(r"the next skill is", re.IGNORECASE),
]
NON_FILE_TARGET_RE = re.compile(r"^(?:[A-Za-z][A-Za-z0-9+.-]*:|#)")


@dataclass(frozen=True)
class Violation:
    file: str
    rule: str
    detail: str
    line: int | None = None

    def __str__(self) -> str:
        where = f"{self.file}:{self.line}" if self.line else self.file
        return f"{where}: [{self.rule}] {self.detail}"


def _is_placeholder(target: str) -> bool:
    return any(ch in target for ch in "<>{}")


def _scan_file(path: Path, rel: str, skill: str) -> list[Violation]:
    found: list[Violation] = []
    in_fence = False
    check_mentions = skill not in VERBATIM_SKILLS
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if FENCE_RE.match(line):
            in_fence = not in_fence
        for match in ABSOLUTE_PATH_RE.finditer(line):
            found.append(
                Violation(rel, ABSOLUTE_PATH, f"absolute path {match.group(0)!r}", number)
            )
        if check_mentions:
            for pattern in MENTION_RES:
                if pattern.search(line):
                    found.append(
                        Violation(
                            rel,
                            FORBIDDEN_MENTION,
                            f"mentions {pattern.pattern!r}",
                            number,
                        )
                    )
        if in_fence:
            continue
        for match in LINK_RE.finditer(line):
            target = match.group(1)
            if NON_FILE_TARGET_RE.match(target) or _is_placeholder(target):
                continue
            file_part = target.split("#", 1)[0].split("?", 1)[0]
            if file_part and not (path.parent / file_part).exists():
                found.append(
                    Violation(rel, BROKEN_LINK, f"link target {target!r} does not exist", number)
                )
    return found


def lint_catalog(skills_root: Path) -> list[Violation]:
    skills_root = Path(skills_root)
    repo_root = skills_root.parent
    violations: list[Violation] = []
    for skill_dir in sorted(p for p in skills_root.iterdir() if p.is_dir()):
        for path in sorted(skill_dir.rglob("*.md")):
            rel = path.relative_to(repo_root).as_posix()
            violations.extend(_scan_file(path, rel, skill_dir.name))
    return violations


def load_binding_sources(repo_root: Path) -> dict[str, dict]:
    """The reference bindings: file label -> {stage: binding}.

    Covers the core defaults and every harness's `bindings.json`.
    """
    repo_root = Path(repo_root)
    core_src = str(repo_root / "core" / "src")
    if core_src not in sys.path:
        sys.path.insert(0, core_src)
    from mllc_core.bindings import DEFAULT_BINDINGS

    sources: dict[str, dict] = {CORE_BINDINGS_FILE: DEFAULT_BINDINGS}
    for harness in HARNESSES:
        label = f"adapters/{harness}/bindings.json"
        raw = json.loads((repo_root / label).read_text(encoding="utf-8"))
        sources[label] = raw["bindings"] if "bindings" in raw else raw
    return sources


def lint_bindings(skills_root: Path, sources: dict[str, dict]) -> list[Violation]:
    """Every skill a reference binding names exists in the shared source."""
    skills_root = Path(skills_root)
    violations: list[Violation] = []
    for label, bindings in sources.items():
        for stage, entry in bindings.items():
            named = [("nuclear", entry["nuclear"])]
            named += [("support", skill) for skill in entry.get("support", [])]
            for role, skill in named:
                if not (skills_root / skill / "SKILL.md").is_file():
                    violations.append(
                        Violation(
                            label,
                            MISSING_BOUND_SKILL,
                            f"stage {stage!r} binds {role} skill {skill!r}, "
                            f"which is not in skills/",
                        )
                    )
    return violations
