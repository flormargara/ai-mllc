"""Which skill satisfies a stage's capabilities: the binding configuration.

A stage contract declares abstract **capabilities** — slots such as
"investigate sources" or "run experiments" — never a skill. A **skill is a
binding** that satisfies one or more of those capabilities. This module
owns the executable binding configuration: it maps each stage to the
capabilities its contract declares and the skills the reference project
binds to satisfy them, and it resolves the effective binding for a stage.

The binding configuration is project data, not framework code, exactly like
the golden-rule catalog: this module ships the loader, the resolver, and the
reference project's defaults, and a project may override them. Substituting
a binding never changes a stage's contract or its expected result — same
envelope, same closing conditions, different muscle — so resolving a binding
is a lookup here, never a change to the rest of the core.

Every stage resolves to a nuclear binding; no stage is an exception. A
stage's scientific work always runs through its bound nuclear skill, and
the framework never produces that work itself.

Where the project's binding configuration lives is the harness adapter's
choice: it passes its configuration directory in (see ``harness``), and
this module only reads the file it is pointed at.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mllc_core.errors import ValidationError

# The reference project's default bindings, one entry per stage. Each entry
# names the capabilities the stage's contract declares, the nuclear skill
# that carries the stage's scientific work, and the support skills a nuclear
# skill or the Data Scientist may call for cross-cutting help. A project
# overrides these with its own binding configuration.
DEFAULT_BINDINGS: dict[str, dict[str, Any]] = {
    "intake": {
        "capabilities": ["frame-initiative"],
        "nuclear": "frame-initiative",
        "support": [],
    },
    "understand": {
        "capabilities": ["investigate-sources", "assess-feasibility"],
        "nuclear": "athena-lake-explorer",
        "support": ["feature-store-explorer", "s3-persistence-explorer"],
    },
    "observe": {
        "capabilities": ["delimit-universe", "define-target", "design-validation"],
        "nuclear": "training-universe-builder",
        "support": ["athena-lake-explorer", "notebook-report"],
    },
    "features": {
        "capabilities": ["harvest-features", "assess-reuse"],
        "nuclear": "athena-feature-engineer",
        "support": [
            "feature-store-explorer",
            "feature-builder",
            "feature-constructor",
            "athena-lake-explorer",
            "feature-selection",
            "notebook-report",
        ],
    },
    "dataset": {
        "capabilities": ["assemble-dataset", "guard-integrity"],
        "nuclear": "modeling-dataset-builder",
        "support": ["athena-lake-explorer", "notebook-report"],
    },
    "model": {
        "capabilities": ["run-experiments", "evaluate-solution"],
        "nuclear": "ml-modeling-lab",
        "support": ["feature-selection", "notebook-report"],
    },
    "deploy": {
        "capabilities": ["desplegar"],
        "nuclear": "sagemaker-mlops-pipeline",
        "support": ["s3-persistence-explorer"],
    },
}


def is_name_list(value: Any) -> bool:
    """Whether ``value`` is a list of non-empty skill or capability names."""
    return isinstance(value, list) and all(
        isinstance(item, str) and item for item in value
    )


@dataclass(frozen=True)
class StageBinding:
    """The effective binding for one stage."""

    stage: str
    capabilities: tuple[str, ...]
    nuclear: str
    support: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "stage": self.stage,
            "capabilities": list(self.capabilities),
            "nuclear": self.nuclear,
            "support": list(self.support),
        }

    def skills(self) -> tuple[str, ...]:
        """Every skill this binding names, nuclear first, then support."""
        return (self.nuclear, *self.support)


class UnknownBinding(ValidationError):
    """Raised when a stage has no binding in the configuration.

    A structured validation error: the caller fixes the binding
    configuration and retries; nothing was written.
    """


@dataclass(frozen=True)
class BindingCatalog:
    """The binding configuration: stage -> effective binding."""

    bindings: dict[str, StageBinding]

    def resolve(self, stage: str) -> StageBinding:
        """The effective binding for ``stage``.

        Raises ``UnknownBinding`` when the configuration names no binding
        for the stage — a stage with no nuclear skill is a misconfiguration,
        not a licence to let the framework do the work itself.
        """
        binding = self.bindings.get(stage)
        if binding is None:
            raise UnknownBinding(
                f"no skill is bound to stage {stage!r} in the binding "
                "configuration; every stage runs its work through a bound "
                "nuclear skill",
                stage=stage,
                bound_stages=sorted(self.bindings),
            )
        return binding

    @staticmethod
    def entry_problems(stage: str, entry: Any) -> list[str]:
        """Every shape problem of one stage's binding entry, as messages.

        An entry is an object naming a nuclear skill, with optional
        ``capabilities`` and ``support`` lists of non-empty names.
        """
        if not isinstance(entry, dict):
            return [f"binding for stage {stage!r} must be an object"]
        problems: list[str] = []
        nuclear = entry.get("nuclear")
        if not isinstance(nuclear, str) or not nuclear:
            problems.append(f"binding for stage {stage!r} must name a nuclear skill")
        for key in ("capabilities", "support"):
            if not is_name_list(entry.get(key, [])):
                problems.append(
                    f"binding for stage {stage!r}: {key!r} must be a list of "
                    "skill or capability names"
                )
        return problems

    @classmethod
    def from_mapping(cls, raw: dict[str, Any]) -> "BindingCatalog":
        """A catalog from a stage -> entry mapping.

        Raises ``ValidationError`` on the first entry with a shape problem
        (see ``entry_problems``).
        """
        bindings: dict[str, StageBinding] = {}
        for stage, entry in raw.items():
            problems = cls.entry_problems(stage, entry)
            if problems:
                raise ValidationError(problems[0], stage=stage)
            bindings[stage] = StageBinding(
                stage=stage,
                capabilities=tuple(entry.get("capabilities", [])),
                nuclear=entry["nuclear"],
                support=tuple(entry.get("support", [])),
            )
        return cls(bindings=bindings)

    @staticmethod
    def default() -> "BindingCatalog":
        """The reference project's default bindings."""
        return BindingCatalog.from_mapping(DEFAULT_BINDINGS)

    @staticmethod
    def read_mapping(path: str | Path | None) -> dict[str, Any]:
        """The raw stage -> entry mapping of a binding file, or the reference.

        The file is a JSON object mapping each stage to its binding, or an
        object with a top-level ``"bindings"`` mapping. A ``None`` path
        yields a copy of the reference project's defaults. A path that does
        not exist or does not hold a JSON mapping is a structured validation
        error. Entries are returned unchecked.
        """
        if path is None:
            return {stage: dict(entry) for stage, entry in DEFAULT_BINDINGS.items()}
        file_path = Path(path)
        if not file_path.is_file():
            raise ValidationError(
                f"binding configuration not found at {file_path}",
                path=str(file_path),
            )
        try:
            raw = json.loads(file_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValidationError(
                f"binding configuration at {file_path} is not valid JSON: {exc}",
                path=str(file_path),
            ) from exc
        if isinstance(raw, dict) and "bindings" in raw:
            raw = raw["bindings"]
        if not isinstance(raw, dict):
            raise ValidationError(
                "a binding configuration must be a JSON object mapping stages "
                "to bindings, or an object with a 'bindings' mapping",
                path=str(file_path),
            )
        return raw

    @staticmethod
    def load(path: str | Path | None) -> "BindingCatalog":
        """Load a binding configuration from JSON, or the reference default.

        ``read_mapping`` then ``from_mapping``: any problem with the file or
        an entry is a structured validation error.
        """
        return BindingCatalog.from_mapping(BindingCatalog.read_mapping(path))
