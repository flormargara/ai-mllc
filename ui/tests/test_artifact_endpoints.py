"""What the panel says about the artifacts of a stage, and what it will serve."""

from __future__ import annotations

import json
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote

import pytest
from mllc_core.operations import Core

from conftest import _serve, as_ref, write_legacy_intake

serving = contextmanager(_serve)


def _listing(panel, stage: str) -> dict:
    return panel.get_json(f"/api/artifacts/{stage}")


def _by_path(payload: dict) -> dict[str, dict]:
    return {a["path"]: a for a in payload["artifacts"]}


def _content(panel, stage: str, path: str):
    return panel.get(f"/api/artifact-content/{stage}?path={quote(path, safe='')}")


def _project(tmp_path: Path, refs, files: dict[str, bytes] | None = None, *, legacy: bool = False) -> Path:
    """A project whose intake result carries ``refs``, with the given files on disk.

    The files are written after the result is recorded, so the ones no
    reference names stay unreferenced. With ``legacy`` the result is written
    with the previous journal schema and ``refs`` are stored verbatim.
    """
    root = tmp_path / "project"
    if legacy:
        write_legacy_intake(root / ".mllc", refs)
    else:
        core = Core(root / ".mllc")
        core.initialize()
        core.record_result(
            stage="intake",
            content={"conclusion": "Alcance acordado."},
            artifact_refs=tuple(as_ref(r) for r in refs),
            expected_last_seq=core.journal.last_seq(),
        )
    for rel, data in (files or {}).items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    return root


# -- discovery ----------------------------------------------------------


def test_referenced_artifacts_come_first_then_the_unreferenced_ones(demo_panel) -> None:
    payload = _listing(demo_panel, "features")
    assert payload["status"] == "ok" and payload["stage"] == "features"
    assert [(a["path"], a["origin"]) for a in payload["artifacts"]] == [
        ("mllc-artifacts/features/importancia.png", "referenced"),
        ("mllc-artifacts/features/correlaciones.md", "referenced"),
        ("mllc-artifacts/features/auditoria/notas.md", "unreferenced"),
    ]


def test_a_reference_to_a_missing_file_is_marked_missing_and_keeps_its_label(demo_panel) -> None:
    artifacts = _by_path(_listing(demo_panel, "features"))
    missing = artifacts["mllc-artifacts/features/correlaciones.md"]
    assert missing["state"] == "missing"
    assert missing["label"] == "Correlaciones con el target"
    assert missing["content_url"] is None
    assert missing["size"] is None


def test_a_found_artifact_reports_its_name_type_and_size(demo_panel, demo_project: Path) -> None:
    found = _by_path(_listing(demo_panel, "intake"))["mllc-artifacts/intake/brief.md"]
    assert found["state"] == "found"
    assert found["name"] == "brief.md"
    assert found["extension"] == ".md"
    assert found["size"] == (demo_project / "mllc-artifacts/intake/brief.md").stat().st_size
    assert found["modified_at"]


def test_a_file_left_unreferenced_when_recording_is_listed_as_registered_for_the_nuclear(demo_panel) -> None:
    payload = _listing(demo_panel, "observe")
    assert [(a["path"], a["origin"], a["state"]) for a in payload["artifacts"]] == [
        ("mllc-artifacts/observe/universo.md", "referenced", "found")
    ]
    (universo,) = payload["artifacts"]
    assert universo["auto"] is True
    assert universo["description"] is None
    assert universo["skill"] == "training-universe-builder"


def test_a_declared_reference_carries_its_description_and_skill(demo_panel) -> None:
    brief = _by_path(_listing(demo_panel, "intake"))["mllc-artifacts/intake/brief.md"]
    assert brief["auto"] is False
    assert brief["description"] == "Brief del proyecto"
    assert brief["skill"] == "frame-initiative"


def test_a_previous_schema_reference_has_no_skill_and_is_not_auto_registered(tmp_path: Path) -> None:
    root = _project(tmp_path, [{"path": "a.txt", "label": "Etiqueta"}], {"a.txt": b"a"}, legacy=True)
    with serving(root / ".mllc") as panel:
        (only,) = _listing(panel, "intake")["artifacts"]
    assert (only["description"], only["skill"], only["auto"]) == ("Etiqueta", None, False)


def test_the_scan_is_recursive_and_sorted(tmp_path: Path) -> None:
    root = _project(
        tmp_path,
        [],
        {
            "mllc-artifacts/intake/b.txt": b"b",
            "mllc-artifacts/intake/a.txt": b"a",
            "mllc-artifacts/intake/deep/er/c.log": b"c",
        },
    )
    with serving(root / ".mllc") as panel:
        paths = [a["path"] for a in _listing(panel, "intake")["artifacts"]]
    assert paths == [
        "mllc-artifacts/intake/a.txt",
        "mllc-artifacts/intake/b.txt",
        "mllc-artifacts/intake/deep/er/c.log",
    ]


def test_the_scan_leaves_out_the_stage_scratch_directory(tmp_path: Path) -> None:
    root = _project(
        tmp_path,
        [],
        {
            "mllc-artifacts/intake/resumen.md": b"# r",
            "mllc-artifacts/intake/scratch/tmp_probe.sql": b"select 1",
        },
    )
    with serving(root / ".mllc") as panel:
        paths = [a["path"] for a in _listing(panel, "intake")["artifacts"]]
    assert paths == ["mllc-artifacts/intake/resumen.md"]


def test_the_scan_leaves_out_hidden_files_and_directories(tmp_path: Path) -> None:
    root = _project(
        tmp_path,
        [],
        {
            "mllc-artifacts/intake/resumen.md": b"# r",
            "mllc-artifacts/intake/.ipynb_checkpoints/x": b"x",
            "mllc-artifacts/intake/.hidden": b"h",
            "mllc-artifacts/intake/sub/.hidden": b"h",
            "mllc-artifacts/intake/sub/.cache/y": b"y",
        },
    )
    with serving(root / ".mllc") as panel:
        paths = [a["path"] for a in _listing(panel, "intake")["artifacts"]]
    assert paths == ["mllc-artifacts/intake/resumen.md"]


def test_a_scratch_file_that_a_result_references_is_listed_as_referenced(tmp_path: Path) -> None:
    scratch_file = "mllc-artifacts/intake/scratch/elegido.sql"
    root = _project(
        tmp_path,
        [scratch_file],
        {scratch_file: b"select 1", "mllc-artifacts/intake/scratch/otro.sql": b"select 2"},
    )
    with serving(root / ".mllc") as panel:
        artifacts = _by_path(_listing(panel, "intake"))
    assert set(artifacts) == {scratch_file}
    assert (artifacts[scratch_file]["origin"], artifacts[scratch_file]["state"]) == ("referenced", "found")


def test_a_scratch_directory_that_is_not_directly_under_the_stage_is_scanned(tmp_path: Path) -> None:
    root = _project(
        tmp_path,
        [],
        {
            "mllc-artifacts/intake/sub/scratch/kept.txt": b"k",
            "mllc-artifacts/intake/scratch/dropped.txt": b"d",
        },
    )
    with serving(root / ".mllc") as panel:
        paths = [a["path"] for a in _listing(panel, "intake")["artifacts"]]
    assert paths == ["mllc-artifacts/intake/sub/scratch/kept.txt"]


def test_excluded_files_do_not_count_toward_the_scan_cap_or_the_truncation_marker(tmp_path: Path) -> None:
    files = {f"mllc-artifacts/intake/scratch/s{i:04d}.txt": b"x" for i in range(300)}
    files.update({f"mllc-artifacts/intake/.cache/h{i:04d}.txt": b"x" for i in range(300)})
    files.update({f"mllc-artifacts/intake/real{i:03d}.txt": b"x" for i in range(500)})
    root = _project(tmp_path, [], files)
    with serving(root / ".mllc") as panel:
        payload = _listing(panel, "intake")
    assert payload["truncated"] is False
    assert len(payload["artifacts"]) == 500


def test_a_referenced_file_inside_the_artifacts_directory_is_not_listed_twice(demo_panel) -> None:
    paths = [a["path"] for a in _listing(demo_panel, "intake")["artifacts"]]
    assert paths == ["mllc-artifacts/intake/brief.md"]


def test_a_reference_to_a_file_outside_the_artifacts_directory_is_listed_once(tmp_path: Path) -> None:
    root = _project(tmp_path, ["docs/notas.md"], {"docs/notas.md": b"# n"})
    with serving(root / ".mllc") as panel:
        (only,) = _listing(panel, "intake")["artifacts"]
    assert (only["path"], only["origin"], only["state"]) == ("docs/notas.md", "referenced", "found")


def test_the_same_file_referenced_in_two_spellings_is_listed_once(tmp_path: Path) -> None:
    root = _project(tmp_path, ["docs/notas.md", "./docs//notas.md"], {"docs/notas.md": b"# n"})
    with serving(root / ".mllc") as panel:
        assert len(_listing(panel, "intake")["artifacts"]) == 1


def test_a_previous_schema_reference_may_be_a_plain_path_or_an_object_with_path_and_label(tmp_path: Path) -> None:
    refs = ["plain.txt", {"path": "object.txt"}, {"path": "labeled.txt", "label": "Con etiqueta"}]
    root = _project(tmp_path, refs, {"plain.txt": b"1", "object.txt": b"2", "labeled.txt": b"3"}, legacy=True)
    with serving(root / ".mllc") as panel:
        artifacts = _by_path(_listing(panel, "intake"))
    assert set(artifacts) == {"plain.txt", "object.txt", "labeled.txt"}
    assert artifacts["plain.txt"]["label"] is None
    assert artifacts["object.txt"]["label"] is None
    assert artifacts["labeled.txt"]["label"] == "Con etiqueta"
    assert all(a["state"] == "found" for a in artifacts.values())


@pytest.mark.parametrize(
    "junk",
    [None, 3, 1.5, True, [], ["a.txt"], {}, {"label": "sin ruta"}, {"path": 7}, {"path": None}, {"path": ["x"]}, "", "   ", {"path": ""}],
)
def test_any_other_form_of_reference_is_ignored_without_breaking_the_view(tmp_path: Path, junk) -> None:
    root = _project(tmp_path, [junk, "ok.txt"], {"ok.txt": b"ok"}, legacy=True)
    with serving(root / ".mllc") as panel:
        payload = _listing(panel, "intake")
    assert [a["path"] for a in payload["artifacts"]] == ["ok.txt"]


def test_a_non_text_label_is_dropped_but_the_artifact_stays(tmp_path: Path) -> None:
    root = _project(tmp_path, [{"path": "ok.txt", "label": 12}], {"ok.txt": b"ok"}, legacy=True)
    with serving(root / ".mllc") as panel:
        (only,) = _listing(panel, "intake")["artifacts"]
    assert only["path"] == "ok.txt" and only["label"] is None


def test_an_artifact_names_the_result_that_references_it(demo_panel) -> None:
    stage = demo_panel.get_json("/api/stage/dataset")
    by_selection = {r["selection"]: r["result_id"] for r in stage["results"]}
    artifacts = _by_path(_listing(demo_panel, "dataset"))
    assert artifacts["mllc-artifacts/dataset/resumen_v2.md"]["result_id"] == by_selection["vigente"]
    assert artifacts["mllc-artifacts/dataset/resumen_v2.md"]["selection"] == "vigente"
    assert artifacts["mllc-artifacts/dataset/resumen_v1.md"]["result_id"] == by_selection["sustituido"]
    assert artifacts["mllc-artifacts/dataset/resumen_v1.md"]["selection"] == "sustituido"
    assert [a["path"] for a in _listing(demo_panel, "dataset")["artifacts"]][0].endswith("resumen_v2.md")


def test_unreferenced_artifacts_name_no_result(demo_panel) -> None:
    notas = _by_path(_listing(demo_panel, "features"))["mllc-artifacts/features/auditoria/notas.md"]
    assert notas["origin"] == "unreferenced"
    assert notas["result_id"] is None and notas["selection"] is None
    assert notas["skill"] is None and notas["auto"] is False


def test_a_notebook_is_listed_by_name_and_path_and_its_content_is_not_offered(demo_panel) -> None:
    notebook = _by_path(_listing(demo_panel, "model"))["mllc-artifacts/model/experimentos.ipynb"]
    assert notebook["origin"] == "referenced" and notebook["state"] == "found"
    assert notebook["label"] == "Notebook de experimentos"
    assert notebook["servable"] is False
    assert notebook["content_url"] is None


def test_servable_artifacts_carry_the_address_of_their_content(demo_panel) -> None:
    brief = _by_path(_listing(demo_panel, "intake"))["mllc-artifacts/intake/brief.md"]
    assert brief["servable"] is True
    status, _, body = demo_panel.get("/" + brief["content_url"])
    assert status == 200
    assert body.startswith(b"# Brief: churn")


def test_a_short_listing_is_not_marked_as_cut(demo_panel) -> None:
    assert _listing(demo_panel, "intake")["truncated"] is False


def test_a_stage_without_references_or_files_lists_nothing(tmp_path: Path) -> None:
    root = _project(tmp_path, [])
    with serving(root / ".mllc") as panel:
        assert _listing(panel, "intake")["artifacts"] == []
        assert _listing(panel, "deploy")["artifacts"] == []


def test_an_unknown_stage_is_404(demo_panel) -> None:
    assert demo_panel.get("/api/artifacts/nope")[0] == 404
    assert _content(demo_panel, "nope", "a.md")[0] == 404


def test_without_an_initiative_the_listing_is_empty_not_an_error(empty_panel) -> None:
    status, _, body = empty_panel.get("/api/artifacts/intake")
    assert status == 200
    assert json.loads(body)["status"] == "empty"


def test_the_listing_carries_the_fingerprint_of_the_state(demo_panel) -> None:
    assert _listing(demo_panel, "intake")["fingerprint"] == demo_panel.get_json("/api/seq")["fingerprint"]


def test_a_new_file_shows_up_on_the_next_request(demo_panel, demo_project: Path) -> None:
    before = _listing(demo_panel, "deploy")["artifacts"]
    (demo_project / "mllc-artifacts/deploy/nuevo.txt").write_text("hola", encoding="utf-8")
    after = _listing(demo_panel, "deploy")["artifacts"]
    assert len(after) == len(before) + 1


def test_a_very_large_directory_is_cut_and_says_so(tmp_path: Path) -> None:
    files = {f"mllc-artifacts/intake/f{i:04d}.txt": b"x" for i in range(620)}
    root = _project(tmp_path, [], files)
    with serving(root / ".mllc") as panel:
        payload = _listing(panel, "intake")
    assert payload["truncated"] is True
    assert len(payload["artifacts"]) == 500


# -- path safety --------------------------------------------------------

SECRET = b"TOP-SECRET-CONTENT"


def _hostile_project(tmp_path: Path):
    """A project whose intake result references paths that try to leave the root."""
    (tmp_path / "secret.txt").write_bytes(SECRET)
    (tmp_path / "outside").mkdir()
    (tmp_path / "outside" / "data.txt").write_bytes(SECRET)
    root = _project(
        tmp_path,
        [
            "../secret.txt",
            {"path": "mllc-artifacts/../../secret.txt", "label": "escape"},
            str(tmp_path / "secret.txt"),
            "/etc/passwd",
            "mllc-artifacts\\intake\\fine.txt",
            "mllc-artifacts/intake/link.txt",
            "mllc-artifacts/dirlink/data.txt",
        ],
        {"mllc-artifacts/intake/fine.txt": b"fine"},
    )
    (root / "mllc-artifacts/intake/link.txt").symlink_to(tmp_path / "secret.txt")
    (root / "mllc-artifacts/dirlink").symlink_to(tmp_path / "outside", target_is_directory=True)
    (root / "mllc-artifacts/intake/scanned-link.txt").symlink_to(tmp_path / "secret.txt")
    return root


@pytest.fixture(scope="module")
def hostile(tmp_path_factory):
    """One shared hostile project served once: these tests only read it."""
    base = tmp_path_factory.mktemp("hostile")
    root = _hostile_project(base)
    yield from (_HostilePanel(base, panel) for panel in _serve(root / ".mllc"))


class _HostilePanel:
    def __init__(self, base: Path, panel) -> None:
        self.base, self.panel = base, panel


HOSTILE = [
    "../secret.txt",
    "mllc-artifacts/../../secret.txt",
    "/etc/passwd",
    "mllc-artifacts\\intake\\fine.txt",
    "mllc-artifacts/intake/link.txt",
    "mllc-artifacts/dirlink/data.txt",
]


def test_references_that_leave_the_root_are_listed_as_rejected_without_a_way_to_read_them(hostile) -> None:
    tmp_path = hostile.base
    artifacts = _by_path(_listing(hostile.panel, "intake"))
    for path in HOSTILE:
        assert artifacts[path]["state"] == "rejected", path
        assert artifacts[path]["content_url"] is None
        assert artifacts[path]["size"] is None
        assert artifacts[path]["servable"] is False
    assert any(a["state"] == "rejected" and a["path"] == str(tmp_path / "secret.txt") for a in artifacts.values())


def test_a_scanned_symlink_that_escapes_the_root_is_not_listed(hostile) -> None:
    artifacts = _by_path(_listing(hostile.panel, "intake"))
    assert "mllc-artifacts/intake/scanned-link.txt" not in artifacts
    assert artifacts["mllc-artifacts/intake/fine.txt"]["state"] == "found"


def test_the_listing_never_contains_the_bytes_of_a_file_outside_the_root(hostile) -> None:
    _, _, body = hostile.panel.get("/api/artifacts/intake")
    assert SECRET not in body


@pytest.mark.parametrize("path", HOSTILE + ["scanned-link.txt", "mllc-artifacts/intake/scanned-link.txt"])
def test_the_content_endpoint_refuses_every_path_that_leaves_the_root(hostile, path: str) -> None:
    status, _, body = _content(hostile.panel, "intake", path)
    assert status == 404
    assert SECRET not in body


@pytest.mark.parametrize(
    "path",
    [
        "../secret.txt",
        "%2e%2e/secret.txt",
        "....//secret.txt",
        "mllc-artifacts/intake/../../../secret.txt",
        "/etc/passwd",
        "\\etc\\passwd",
        "C:/Windows/win.ini",
        "mllc-artifacts/intake/fine.txt\x00.md",
    ],
)
def test_the_content_endpoint_refuses_paths_nobody_referenced(hostile, path: str) -> None:
    status, _, body = _content(hostile.panel, "intake", path)
    assert status == 404
    assert SECRET not in body


def test_the_content_endpoint_does_not_read_files_the_stage_does_not_list(tmp_path: Path) -> None:
    root = _project(tmp_path, [], {"mllc-artifacts/intake/a.txt": b"a", "elsewhere/private.txt": b"private"})
    with serving(root / ".mllc") as panel:
        assert _content(panel, "intake", "mllc-artifacts/intake/a.txt")[0] == 200
        assert _content(panel, "intake", "elsewhere/private.txt")[0] == 404
        assert _content(panel, "understand", "mllc-artifacts/intake/a.txt")[0] == 404


def test_the_content_endpoint_requires_a_path(demo_panel) -> None:
    assert demo_panel.get("/api/artifact-content/intake")[0] == 404
    assert demo_panel.get("/api/artifact-content/intake?path=")[0] == 404


def test_a_project_root_that_is_itself_reached_through_a_symlink_still_serves(tmp_path: Path) -> None:
    real = _project(tmp_path, ["a.txt"], {"a.txt": b"hello"})
    alias = tmp_path / "alias"
    alias.symlink_to(real, target_is_directory=True)
    with serving(alias / ".mllc") as panel:
        assert _content(panel, "intake", "a.txt")[2] == b"hello"


# -- content ------------------------------------------------------------


TYPED = {
    "a.md": "text/markdown", "a.png": "image/png", "a.jpg": "image/jpeg", "a.svg": "image/svg+xml",
    "a.sql": "text/plain", "a.json": "application/json", "a.yml": "text/plain", "a.log": "text/plain",
    "a.txt": "text/plain", "a.csv": "text/csv", "a.html": "text/html", "A.MD": "text/markdown",
}
NOT_ALLOWED = ["a.ipynb", "a.py", "a.exe", "a.pkl", "a.parquet", "noextension", "a.md.bak", ".env", "a.svgz"]


@pytest.fixture(scope="module")
def typed(tmp_path_factory):
    """One project with a file of every allowed type and of several that are not."""
    names = [*TYPED, *NOT_ALLOWED]
    root = _project(tmp_path_factory.mktemp("typed"), names, {n: b"<p>x</p>" for n in names})
    yield from _serve(root / ".mllc")


@pytest.mark.parametrize("name, content_type", sorted(TYPED.items()))
def test_an_allowed_type_is_served_with_its_own_content_type(typed, name: str, content_type: str) -> None:
    status, headers, body = _content(typed, "intake", name)
    assert status == 200
    assert headers["Content-Type"].startswith(content_type)
    assert body == b"<p>x</p>"


@pytest.mark.parametrize("name", NOT_ALLOWED)
def test_a_type_outside_the_allowlist_is_never_served(typed, name: str) -> None:
    artifact = _by_path(_listing(typed, "intake"))[name]
    status, _, body = _content(typed, "intake", name)
    assert artifact["state"] == "found" and artifact["servable"] is False and artifact["content_url"] is None
    assert status == 404
    assert b"<p>x</p>" not in body


def test_served_files_cannot_run_scripts_or_be_sniffed(tmp_path: Path) -> None:
    root = _project(tmp_path, ["x.svg", "x.html"], {"x.svg": b"<svg><script>1</script></svg>", "x.html": b"<script>1</script>"})
    with serving(root / ".mllc") as panel:
        for name in ("x.svg", "x.html"):
            _, headers, _ = _content(panel, "intake", name)
            assert headers["X-Content-Type-Options"] == "nosniff"
            csp = headers["Content-Security-Policy"]
            assert "sandbox" in csp.split("; ") or csp.startswith("sandbox")
            assert "default-src 'none'" in csp
            assert headers["Cache-Control"] == "no-store"


def test_an_oversized_file_is_refused(tmp_path: Path, monkeypatch) -> None:
    from mllc_ui import artifact_types

    monkeypatch.setattr(artifact_types, "MAX_CONTENT_BYTES", 10)
    root = _project(tmp_path, ["big.txt"], {"big.txt": b"x" * 11})
    with serving(root / ".mllc") as panel:
        status, _, body = _content(panel, "intake", "big.txt")
    assert status == 413
    assert b"xxx" not in body


def test_a_directory_named_like_a_file_is_not_served(tmp_path: Path) -> None:
    root = _project(tmp_path, ["folder.txt"], {"folder.txt/inner.txt": b"inner"})
    with serving(root / ".mllc") as panel:
        artifact = _by_path(_listing(panel, "intake"))["folder.txt"]
        assert artifact["state"] == "missing"
        assert _content(panel, "intake", "folder.txt")[0] == 404


def test_content_is_read_fresh_from_disk_each_time(demo_panel, demo_project: Path) -> None:
    path = "mllc-artifacts/intake/brief.md"
    assert _content(demo_panel, "intake", path)[2].startswith(b"# Brief")
    (demo_project / path).write_text("# Cambiado", encoding="utf-8")
    assert _content(demo_panel, "intake", path)[2] == "# Cambiado".encode()


def test_only_get_is_accepted_on_the_artifact_routes(demo_panel) -> None:
    for method in ("POST", "PUT", "DELETE"):
        assert demo_panel.request(method, "/api/artifacts/intake")[0] == 405
        assert demo_panel.request(method, "/api/artifact-content/intake?path=a.md")[0] == 405
