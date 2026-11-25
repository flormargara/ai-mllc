"""The harness paths the core is handed: where project configuration lives
and where artifacts go.

The core never knows a harness layout. Each harness adapter decides where
its project configuration sits and where a stage's artifacts are written,
and passes those locations in; the core only reads and derives from what it
is given. Every path-dependent piece of the engineered context resolves
through this one value, so all harnesses get the same answer for the same
paths.

- ``config_dir`` — the harness's project configuration directory. The
  project's binding configuration is ``mllc-bindings.json`` inside it; when
  it is absent (or no directory is given) the reference bindings apply.
  The project's golden rule catalog is ``mllc-golden-rules.md`` inside it;
  when it is absent the project has no golden rules.
- ``skills_dir`` — the directory the harness materializes skills into, one
  folder per skill with a ``SKILL.md``. The core checks that the skills a
  binding names exist there; it never reads or writes them.
- ``constitution_file`` — where the harness keeps the project's local
  constitution. The core reports whether it exists; the agent edits it.
- ``artifact_root`` — the initiative-wide root under which each stage's
  artifacts live, one subdirectory per stage. It sits outside the ``.mllc/``
  state root so artifacts never collide with canonical state.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

# The project's binding configuration, by name, inside the configuration
# directory the harness passes.
BINDINGS_FILENAME = "mllc-bindings.json"

# The project's golden rule catalog, by name, inside the configuration
# directory the harness passes.
CATALOG_FILENAME = "mllc-golden-rules.md"

# The manifest that makes a folder in the skills directory a skill.
SKILL_MANIFEST = "SKILL.md"

# The artifact root used when the harness passes none. Relative to the
# working directory (the project root), and harness-neutral.
DEFAULT_ARTIFACT_ROOT = "mllc-artifacts"


@dataclass(frozen=True)
class HarnessPaths:
    """The locations a harness adapter hands the core."""

    config_dir: Path | None = None
    artifact_root: str = DEFAULT_ARTIFACT_ROOT
    skills_dir: Path | None = None
    constitution_file: Path | None = None

    def binding_config_file(self) -> Path | None:
        """The project's binding configuration, or ``None`` when absent."""
        if self.config_dir is None:
            return None
        candidate = Path(self.config_dir) / BINDINGS_FILENAME
        return candidate if candidate.is_file() else None

    def catalog_file(self) -> Path | None:
        """The project's golden rule catalog, or ``None`` when absent."""
        if self.config_dir is None:
            return None
        candidate = Path(self.config_dir) / CATALOG_FILENAME
        return candidate if candidate.is_file() else None

    def skill_exists(self, name: str) -> bool:
        """Whether the harness has a skill ``name`` (a folder with a SKILL.md)."""
        if self.skills_dir is None:
            return False
        return (Path(self.skills_dir) / name / SKILL_MANIFEST).is_file()

    def artifact_location(self, stage: str) -> dict[str, Any]:
        """Where ``stage``'s bound skill persists its artifacts.

        ``root`` is the initiative-wide base; ``stage_dir`` is this stage's
        own output location — the directory a producing skill writes under.
        A nuclear skill takes ``stage_dir`` from the context and passes it
        (or a subdirectory of it) to any support skill it invokes, so a
        support skill never chooses where to write.
        """
        return {
            "root": self.artifact_root,
            "stage_dir": f"{self.artifact_root}/{stage}",
        }
