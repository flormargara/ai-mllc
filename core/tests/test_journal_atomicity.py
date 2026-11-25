import json

from mllc_core.errors import ConflictError
from mllc_core.journal import Journal, JournalEntry
from mllc_core.operations import Core


def test_append_rejects_stale_expected_seq_without_mutating(core: Core) -> None:
    core.initialize()
    last_seq_before = core.journal.last_seq()
    files_before = sorted(p.name for p in core.journal.journal_dir.glob("*.json"))

    entry = JournalEntry(
        seq=0,
        kind="result_recorded",
        recorded_at="2026-01-01T00:00:00+00:00",
        schema_version=1,
        payload={"header": {}, "content": {}},
    )
    try:
        core.journal.append(expected_last_seq=last_seq_before - 1 if last_seq_before else 5, entry=entry)
        raised = False
    except ConflictError:
        raised = True

    assert raised is True
    files_after = sorted(p.name for p in core.journal.journal_dir.glob("*.json"))
    assert files_before == files_after
    assert core.journal.last_seq() == last_seq_before


def test_entries_are_numbered_and_immutable_files(tmp_path) -> None:
    journal = Journal(tmp_path / ".mllc")
    e1 = journal.append(
        expected_last_seq=0,
        entry=JournalEntry(0, "initiative_created", "t0", 1, {"initiative_id": "x"}),
    )
    e2 = journal.append(
        expected_last_seq=1,
        entry=JournalEntry(0, "result_recorded", "t1", 1, {"header": {}, "content": {}}),
    )
    assert e1.seq == 1
    assert e2.seq == 2

    files = sorted(p.name for p in journal.journal_dir.glob("*.json"))
    assert files == ["000001-initiative_created.json", "000002-result_recorded.json"]

    # each file is valid, standalone JSON and is never rewritten in place
    with (journal.journal_dir / files[0]).open() as fh:
        data = json.load(fh)
    assert data["seq"] == 1
    assert data["kind"] == "initiative_created"


def test_run_dir_is_segregated_and_gitignored(tmp_path) -> None:
    journal = Journal(tmp_path / ".mllc")
    journal.ensure_dirs()
    gitignore = journal.run_dir / ".gitignore"
    assert gitignore.exists()
    assert gitignore.read_text().strip() == "*"


def _seeded_core(core: Core) -> Core:
    core.initialize()
    return core


def _observe(core: Core) -> tuple:
    entries = core.journal.read_all()
    return (
        core.journal.last_seq(),
        [e.to_dict() for e in entries],
        [e.to_dict() for e in core.journal.iter_all()],
        core.inspect(),
    )


def test_readers_ignore_partially_written_temp_entry(core: Core) -> None:
    _seeded_core(core)
    before = _observe(core)

    tmp = core.journal.journal_dir / ".tmp-000002-abc123.json"
    tmp.write_text('{"seq": 2, "kind": "result_rec', encoding="utf-8")

    assert _observe(core) == before


def test_readers_ignore_complete_temp_entry_before_rename(core: Core) -> None:
    _seeded_core(core)
    before = _observe(core)

    tmp = core.journal.journal_dir / ".tmp-000002-abc123.json"
    tmp.write_text(
        json.dumps(
            {
                "seq": 2,
                "kind": "result_recorded",
                "recorded_at": "t",
                "schema_version": 1,
                "payload": {"header": {}, "content": {}},
            }
        ),
        encoding="utf-8",
    )

    assert _observe(core) == before


def test_last_seq_ignores_temp_entry_in_otherwise_empty_journal(tmp_path) -> None:
    journal = Journal(tmp_path / ".mllc")
    journal.ensure_dirs()
    (journal.journal_dir / ".tmp-000001-abc123.json").write_text("{", encoding="utf-8")

    assert journal.last_seq() == 0
    assert journal.read_all() == []
    assert list(journal.iter_all()) == []


def test_append_succeeds_with_stray_temp_entry_present(tmp_path) -> None:
    journal = Journal(tmp_path / ".mllc")
    journal.ensure_dirs()
    (journal.journal_dir / ".tmp-000001-abc123.json").write_text("{", encoding="utf-8")

    written = journal.append(
        expected_last_seq=0,
        entry=JournalEntry(0, "initiative_created", "t0", 1, {"initiative_id": "x"}),
    )

    assert written.seq == 1
    assert [e.seq for e in journal.read_all()] == [1]
