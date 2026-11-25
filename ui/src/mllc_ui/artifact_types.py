"""Which stage artifacts the panel will send to the browser, and how.

This is the single place that decides it. A file whose extension is not in
``SERVABLE_TYPES`` is listed by name and path only and its bytes are never
served, whatever the page asks for. Adding a type here is what lets a new
renderer receive content.
"""

from __future__ import annotations

from pathlib import Path

# extension (lower case, with the dot) -> Content-Type of the bytes served
SERVABLE_TYPES: dict[str, str] = {
    ".md": "text/markdown; charset=utf-8",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".svg": "image/svg+xml",
    ".sql": "text/plain; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".yml": "text/plain; charset=utf-8",
    ".log": "text/plain; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
    ".csv": "text/csv; charset=utf-8",
    ".html": "text/html; charset=utf-8",
}

# Larger files are refused rather than streamed into the page.
MAX_CONTENT_BYTES = 10 * 1024 * 1024

# A csv is never sent whole: at most this many lines and this many bytes of
# its start (whichever is reached first) leave the server, so a huge table
# costs the same as a small one.
CSV_MAX_LINES = 200
CSV_MAX_BYTES = 256 * 1024

# Served files are inert: no scripts, no network, no form posts, and they can
# be framed only by the panel itself (which sandboxes the frame on its side).
CONTENT_SECURITY_POLICY = (
    "sandbox; default-src 'none'; style-src 'unsafe-inline'; img-src data:; frame-ancestors 'self'"
)

# A report (html) may run its own scripts, but only inside an opaque origin:
# the sandbox never grants ``allow-same-origin``, so it cannot reach the page,
# the panel's API or its storage, and it still has no network, frames or forms.
HTML_CONTENT_SECURITY_POLICY = (
    "sandbox allow-scripts; default-src 'none'; script-src 'unsafe-inline'; "
    "style-src 'unsafe-inline'; img-src data:; frame-ancestors 'self'"
)


def extension_of(path: Path | str) -> str:
    """The lower-case extension of a file name, with its dot ('' when none)."""
    return Path(path).suffix.lower()


def content_type_for(path: Path | str) -> str | None:
    """The Content-Type to serve ``path`` with, or ``None`` when it is not servable."""
    return SERVABLE_TYPES.get(extension_of(path))


def content_security_policy_for(path: Path | str) -> str:
    """The Content-Security-Policy to serve ``path`` with."""
    if extension_of(path) == ".html":
        return HTML_CONTENT_SECURITY_POLICY
    return CONTENT_SECURITY_POLICY


def is_truncated_on_the_server(path: Path | str) -> bool:
    """Whether only the start of ``path`` is ever sent (a csv table)."""
    return extension_of(path) == ".csv"


def is_servable(path: Path | str) -> bool:
    return content_type_for(path) is not None
