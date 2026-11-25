"""The export script of `modeling-dataset-builder` runs wherever the skills are provisioned.

Seam: the script's command line (`--dry-run` renders and validates every snapshot and
never queries data). The script reaches `data-explorer` through the skills folder it
sits in, or through `--data-explorer-dir` / `DATA_EXPLORER_DIR`.

Most tests stand a minimal `data-explorer` in place (the three functions the script
relies on), so they need nothing installed. Two tests run against the real shared
copy: a dry run, and a full export on DuckDB; they need `jinja2` and `duckdb`.
"""

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILLS = REPO_ROOT / "skills"
SKILL_NAME = "modeling-dataset-builder"
EXPLORER_NAME = "data-explorer"

STUB_EXPLORER = '''
import re

def render_template(sql, params=None):
    out = sql
    for key, value in (params or {}).items():
        out = out.replace("{{ " + key + " }}", str(value))
    if "{{" in out:
        raise ValueError("Falta parámetro en la query")
    return out

def validate_read_only(sql):
    if re.search(r"\\b(INSERT|DROP|DELETE|CREATE)\\b", sql, re.I):
        raise ValueError("La query contiene una operación mutante no permitida.")
    return sql

def query(sql):
    raise AssertionError("dry-run must not query data")
'''

RECIPE = "SELECT entidad, fecha_corte FROM spine WHERE fecha_corte = DATE '{{ fecha_corte }}' AND h = {{ horizonte }}\n"
UNIVERSE = "SELECT * FROM UNNEST(ARRAY[DATE '2026-01-05', DATE '2026-01-12', DATE '2026-01-05']) AS t(fecha_corte)\n"


def provision(root: Path, *, explorer: bool = True, real_explorer: bool = False) -> Path:
    """Lay out a skills folder under `root`; return the exported script."""
    skills = root / "skills"
    shutil.copytree(
        SKILLS / SKILL_NAME,
        skills / SKILL_NAME,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    if explorer:
        if real_explorer:
            shutil.copytree(
                SKILLS / EXPLORER_NAME,
                skills / EXPLORER_NAME,
                ignore=shutil.ignore_patterns("__pycache__", "tests"),
            )
        else:
            assets = skills / EXPLORER_NAME / "assets"
            assets.mkdir(parents=True)
            (assets / "data_query.py").write_text(STUB_EXPLORER, encoding="utf-8")
    return skills / SKILL_NAME / "scripts" / "export_matrix.py"


def run(script: Path, *args: str, cwd: Path, env_extra: dict | None = None):
    env = {k: v for k, v in os.environ.items() if k not in {"DATA_EXPLORER_DIR", "DATA_ENGINE", "DATA_DUCKDB_PATH", "DATA_SETUP_SQL", "DATA_URL"}}
    env["HOME"] = str(cwd / "empty-home")  # no ~/.agents/skills to fall back on
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.update(env_extra or {})
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
    )


@pytest.fixture
def workdir(tmp_path):
    work = tmp_path / "project"
    work.mkdir()
    (work / "recipe.sql").write_text(RECIPE, encoding="utf-8")
    (work / "universe.sql").write_text(UNIVERSE, encoding="utf-8")
    return work


def test_dry_run_renders_each_snapshot_from_a_relocated_skills_folder(tmp_path, workdir):
    script = provision(tmp_path / "somewhere" / "else")
    result = run(
        script,
        "--recipe", "recipe.sql",
        "--dates", "2026-01-05,2026-01-12",
        "--param", "horizonte=7",
        "--dry-run",
        cwd=workdir,
    )
    assert result.returncode == 0, result.stderr
    assert "DATE '2026-01-05' AND h = 7" in result.stdout
    assert "DATE '2026-01-12' AND h = 7" in result.stdout
    assert not (workdir / "exports").exists()


def test_dry_run_takes_the_snapshots_from_the_universe_array_once_each(tmp_path, workdir):
    script = provision(tmp_path / "skills-home")
    result = run(
        script,
        "--recipe", "recipe.sql",
        "--dates-from", "universe.sql",
        "--param", "horizonte=7",
        "--dry-run",
        cwd=workdir,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.count("DATE '2026-01-05' AND") == 1
    assert result.stdout.count("DATE '2026-01-12' AND") == 1


def test_explorer_dir_parameter_replaces_the_sibling_lookup(tmp_path, workdir):
    script = provision(tmp_path / "only-the-builder", explorer=False)
    explorer_home = tmp_path / "elsewhere" / EXPLORER_NAME
    (explorer_home / "assets").mkdir(parents=True)
    (explorer_home / "assets" / "data_query.py").write_text(STUB_EXPLORER, encoding="utf-8")
    result = run(
        script,
        "--recipe", "recipe.sql", "--dates", "2026-01-05", "--param", "horizonte=7",
        "--data-explorer-dir", str(explorer_home), "--dry-run",
        cwd=workdir,
    )
    assert result.returncode == 0, result.stderr


def test_environment_variable_replaces_the_sibling_lookup(tmp_path, workdir):
    script = provision(tmp_path / "only-the-builder", explorer=False)
    explorer_home = tmp_path / "elsewhere" / EXPLORER_NAME
    (explorer_home / "assets").mkdir(parents=True)
    (explorer_home / "assets" / "data_query.py").write_text(STUB_EXPLORER, encoding="utf-8")
    result = run(
        script,
        "--recipe", "recipe.sql", "--dates", "2026-01-05", "--param", "horizonte=7", "--dry-run",
        cwd=workdir,
        env_extra={"DATA_EXPLORER_DIR": str(explorer_home)},
    )
    assert result.returncode == 0, result.stderr


def test_missing_explorer_skill_fails_naming_the_ways_to_provide_it(tmp_path, workdir):
    script = provision(tmp_path / "only-the-builder", explorer=False)
    result = run(
        script,
        "--recipe", "recipe.sql", "--dates", "2026-01-05", "--param", "horizonte=7", "--dry-run",
        cwd=workdir,
    )
    assert result.returncode != 0
    assert "--data-explorer-dir" in result.stderr
    assert EXPLORER_NAME in result.stderr
    assert "Traceback" not in result.stderr


def test_dry_run_rejects_a_recipe_that_is_not_read_only(tmp_path, workdir):
    script = provision(tmp_path / "skills-home")
    (workdir / "bad.sql").write_text("DROP TABLE x -- {{ fecha_corte }} {{ horizonte }}\n", encoding="utf-8")
    result = run(
        script,
        "--recipe", "bad.sql", "--dates", "2026-01-05", "--param", "horizonte=7", "--dry-run",
        cwd=workdir,
    )
    assert result.returncode != 0
    assert "mutante" in result.stderr


def test_a_recipe_parameter_left_unset_fails_before_any_query(tmp_path, workdir):
    script = provision(tmp_path / "skills-home")
    result = run(script, "--recipe", "recipe.sql", "--dates", "2026-01-05", "--dry-run", cwd=workdir)
    assert result.returncode != 0
    assert "Falta parámetro" in result.stderr


def test_dry_run_against_the_real_data_explorer(tmp_path, workdir):
    if importlib.util.find_spec("jinja2") is None:
        pytest.skip("jinja2 is not installed (data-explorer needs it)")
    script = provision(tmp_path / "real", real_explorer=True)
    result = run(
        script,
        "--recipe", "recipe.sql", "--dates", "2026-01-05", "--param", "horizonte=7", "--dry-run",
        cwd=workdir,
    )
    assert result.returncode == 0, result.stderr
    assert "DATE '2026-01-05' AND h = 7" in result.stdout


def test_full_export_on_duckdb_writes_one_part_per_snapshot(tmp_path, workdir):
    for module in ("jinja2", "duckdb", "pyarrow"):
        if importlib.util.find_spec(module) is None:
            pytest.skip(f"{module} is not installed")
    script = provision(tmp_path / "real", real_explorer=True)
    (workdir / "spine.csv").write_text(
        "entidad,fecha_corte\n1,2026-01-05\n2,2026-01-05\n1,2026-01-12\n", encoding="utf-8"
    )
    (workdir / "recipe.sql").write_text(
        "SELECT entidad, fecha_corte FROM 'spine.csv' WHERE fecha_corte = DATE '{{ fecha_corte }}'\n",
        encoding="utf-8",
    )
    result = run(script, "--recipe", "recipe.sql", "--dates-from", "universe.sql", "--out", "exports", cwd=workdir)
    assert result.returncode == 0, result.stderr
    import pandas as pd

    parts = sorted(p.name for p in (workdir / "exports").iterdir())
    assert parts == ["part_2026-01-05.parquet", "part_2026-01-12.parquet"]
    assert len(pd.read_parquet(workdir / "exports")) == 3


def test_script_names_no_user_specific_path():
    source = (SKILLS / SKILL_NAME / "scripts" / "export_matrix.py").read_text(encoding="utf-8")
    for fragment in ("/home/", "/Users/", "/root/", ".agents/skills"):
        assert fragment not in source
