"""The start of a csv table: the only part of it that ever leaves the server.

A table is cut at a line end to ``artifact_types.CSV_MAX_LINES`` lines or
``artifact_types.CSV_MAX_BYTES`` bytes, whichever comes first. The server reads
no more than that from disk, so a huge file is never loaded, let alone sent.
"""

from __future__ import annotations

from dataclasses import dataclass

from mllc_ui import artifact_types


@dataclass(frozen=True)
class Preview:
    body: bytes
    truncated: bool
    lines: int


def cut(prefix: bytes, *, clipped: bool) -> Preview:
    """The preview of a file whose first bytes are ``prefix``.

    ``clipped`` says the file goes on after ``prefix``. ``prefix`` holds at
    most ``CSV_MAX_BYTES`` bytes.
    """
    end = 0
    lines = 0
    while lines < artifact_types.CSV_MAX_LINES:
        newline = prefix.find(b"\n", end)
        if newline < 0:
            break
        end = newline + 1
        lines += 1
    if lines == artifact_types.CSV_MAX_LINES:
        body, truncated = prefix[:end], clipped or end < len(prefix)
    elif not clipped:
        body, truncated = prefix, False  # the whole file, maybe without a final newline
    else:
        # Cut by size: keep whole lines, unless there is not even one.
        body, truncated = (prefix[:end] if end else prefix), True
    shown = body.count(b"\n") + (1 if body and not body.endswith(b"\n") else 0)
    return Preview(body, truncated, shown)
