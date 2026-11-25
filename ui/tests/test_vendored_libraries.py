"""The libraries the page ships: exact versions, recorded hashes, licenses, provenance."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pytest

VENDOR_DIR = Path(__file__).resolve().parents[1] / "src" / "mllc_ui" / "static" / "vendor"
README = VENDOR_DIR / "README.md"

# library -> (file served, text its own banner carries for the pinned version)
LIBRARIES = {
    "marked": ("marked.js", "marked v{version}"),
    "DOMPurify": ("purify.js", "DOMPurify {version}"),
}
LICENSES = {"marked": ["LICENSE-marked.txt"], "DOMPurify": ["LICENSE-DOMPurify.txt", "LICENSE-DOMPurify-MPL.txt"]}


def _section(name: str) -> dict[str, str]:
    """The ``- Field: value`` lines under the ``## <name>`` heading of the provenance README."""
    text = README.read_text(encoding="utf-8")
    match = re.search(rf"^## {re.escape(name)}\n(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    assert match, f"no section for {name} in the provenance README"
    return dict(re.findall(r"^- ([^:\n]+): (.+)$", match.group(1), re.MULTILINE))


@pytest.mark.parametrize("library", LIBRARIES)
def test_the_provenance_readme_records_an_exact_version_and_an_integrity_hash(library: str) -> None:
    fields = _section(library)
    assert re.fullmatch(r"\d+\.\d+\.\d+", fields["Version"]), "pin an exact stable version"
    assert re.fullmatch(r"sha512-[A-Za-z0-9+/]{86}==", fields["Integrity"])
    assert fields["Source"] == (
        f"https://registry.npmjs.org/{library.lower()}/-/{library.lower()}-{fields['Version']}.tgz"
    )
    assert re.fullmatch(r"[0-9a-f]{64}", fields["SHA-256"])


@pytest.mark.parametrize("library", LIBRARIES)
def test_each_vendored_file_matches_the_hash_recorded_for_it(library: str) -> None:
    file_name, _ = LIBRARIES[library]
    recorded = _section(library)["SHA-256"]
    actual = hashlib.sha256((VENDOR_DIR / file_name).read_bytes()).hexdigest()
    assert actual == recorded


@pytest.mark.parametrize("library", LIBRARIES)
def test_each_vendored_file_is_the_version_the_readme_names(library: str) -> None:
    file_name, banner = LIBRARIES[library]
    version = _section(library)["Version"]
    head = (VENDOR_DIR / file_name).read_text(encoding="utf-8")[:400]
    assert banner.format(version=version) in head


@pytest.mark.parametrize("library", LIBRARIES)
def test_the_license_texts_ship_next_to_the_libraries(library: str) -> None:
    for name in LICENSES[library]:
        text = (VENDOR_DIR / name).read_text(encoding="utf-8")
        assert len(text) > 500, name
    assert any(word in (VENDOR_DIR / LICENSES[library][0]).read_text(encoding="utf-8") for word in ("MIT", "Apache"))


def test_the_readme_explains_how_to_verify_the_hashes_again() -> None:
    text = README.read_text(encoding="utf-8")
    assert "npm view" in text and "sha512" in text and "sha256sum" in text


def test_the_readme_carries_no_development_provenance() -> None:
    text = README.read_text(encoding="utf-8")
    assert not re.search(r"#\d+|\bADR\b|\bticket\b|\bissue\b", text, re.IGNORECASE)

