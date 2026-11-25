from mllc_core.operations import Core


def test_initialize_creates_initiative_with_stable_id(core: Core) -> None:
    result = core.initialize()
    assert result["created"] is True
    assert result["initiative_id"].startswith("initiative_")


def test_initialize_is_idempotent(core: Core) -> None:
    first = core.initialize()
    second = core.initialize()
    assert second["created"] is False
    assert second["initiative_id"] == first["initiative_id"]

    # idempotent repetition does not append a second journal entry
    assert core.journal.last_seq() == 1


def test_initiative_id_does_not_derive_from_filesystem_path(tmp_path) -> None:
    core_a = Core(tmp_path / "specs" / "001-some-branch-name" / ".mllc")
    result = core_a.initialize()
    # the id is a generated uuid-based token, unrelated to the path segments
    assert "specs" not in result["initiative_id"]
    assert "001-some-branch-name" not in result["initiative_id"]
