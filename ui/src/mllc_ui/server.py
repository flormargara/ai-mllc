"""The panel's HTTP server: read-only, standard library only.

Only ``GET`` is served. Every other method, on any path, is answered with
``405 Method Not Allowed`` and ``Allow: GET``; the server has no write route
and never touches the journal except to read it through the core.

API endpoints (all return JSON, never cached):

``GET /api/seq``
    ``{"fingerprint": str, "last_seq": int}``. The page polls it and fetches
    the state when the fingerprint changes. The fingerprint combines the last
    journal sequence with the size and modification time of every artifact the
    page lists, so an artifact edited without a new journal entry is noticed.
    It only looks at the journal's sequence and at file metadata, never at
    file contents (see ``live_fingerprint``). Every other payload that carries
    a ``fingerprint`` reports this same token.

``GET /api/state``
    The initiative as the core's ``inspect()`` sees it, plus a presentation
    summary per stage. ``status`` is ``"ok"`` (fields: ``initiative_id``,
    ``created_at``, ``last_seq``, ``fingerprint``, ``stages``,
    ``current_path``, ``next_recommended_stage``, ``optional_next_stage``,
    ``blockers``), ``"empty"`` when the root holds no initiative (HTTP 200),
    or ``"error"`` (HTTP 500, no traceback in the body) when the journal
    cannot be read.

``GET /api/stage/<stage>``
    The results recorded for one of the seven stages (``404`` for any other
    name), current result first: ``{"status": "ok", "stage", "fingerprint",
    "results": [...]}``. Each result has ``result_id``, ``recorded_at``,
    ``selection``, ``validity``, ``depends_on`` (result id and stage), the
    ``envelope`` fields present, ``decisions`` (kind, author, time, reason)
    and ``rule_evaluations`` (rule, version, outcome, effective force, whether
    it is blocking). ``{"status": "empty"}`` when there is no initiative.

``GET /api/artifacts/<stage>``
    The artifacts of one stage (``404`` for any other name), metadata only:
    ``{"status": "ok", "stage", "fingerprint", "truncated", "artifacts":
    [...]}``. First what the stage's results reference, then the files found
    under ``mllc-artifacts/<stage>/`` that nothing references. Each artifact
    has ``path``, ``name``, ``label``, ``extension``, ``origin``
    (``referenced`` or ``unreferenced``), ``state`` (``found``, ``missing`` or
    ``rejected``: a path that leaves the project root), ``result_id`` and
    ``selection`` of the referencing result, ``servable``, ``content_url``
    (null unless the content may be read), ``size`` and ``modified_at``.
    ``{"status": "empty"}`` when there is no initiative.

``GET /api/artifact-content/<stage>?path=<path>``
    The bytes of one artifact, exactly as listed for that stage (``path`` is
    the listed ``path``). ``404`` for anything the stage does not list, for a
    file that is missing or outside the project root, and for a type outside
    ``artifact_types.SERVABLE_TYPES``; ``413`` for a file over the size cap.
    Served inert (no scripts, sniffing off, never cached). A ``.csv`` is cut to
    its first ``CSV_MAX_LINES`` lines (and ``CSV_MAX_BYTES`` bytes) and never
    read whole; ``X-Mllc-Truncated`` (``true``/``false``) and
    ``X-Mllc-Lines-Shown`` say what was sent. An ``.html`` report may run its
    scripts, but in a sandbox without the page's origin (see
    ``artifact_types.HTML_CONTENT_SECURITY_POLICY``).

``GET /api/timeline``
    Every raw journal entry, oldest first: ``{"status": "ok", "fingerprint":
    str, "entries": [...]}``. Each entry has ``seq``, ``kind``, ``recorded_at``
    and ``stage`` (``null`` for the initiative), plus the fields of its kind.
    Answers ``"error"`` (HTTP 500, no traceback) when the journal cannot be
    read.

Static files:

``GET /``
    The page (``static/index.html``).

``GET /static/<path>``
    Files under the package's ``static/`` directory (scripts, styles).
"""

from __future__ import annotations

import json
import os
import re
import stat
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, urlsplit

from mllc_ui import (
    artifact_types,
    csv_preview,
    live_fingerprint,
    stage_artifacts,
    stage_results,
    stages,
    state,
    timeline,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"

_CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
}

# Scripts and styles come from this server only; nothing is framed.
_CONTENT_SECURITY_POLICY = (
    "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'"
)

_STATIC_PATH = re.compile(r"[A-Za-z0-9_\-]+(?:/[A-Za-z0-9_\-]+)*\.[A-Za-z0-9]+")


class _TooLarge(Exception):
    pass


def _read_prefix(path: Path, limit: int) -> tuple[bytes, bool] | None:
    """Up to ``limit`` bytes of a regular file and whether it goes on (a final symbolic link is refused)."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError:
        return None
    with os.fdopen(fd, "rb") as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            return None
        data = handle.read(limit + 1)
    return data[:limit], len(data) > limit


def _read_regular_file(path: Path, limit: int) -> bytes | None:
    """The bytes of a regular file of at most ``limit`` bytes, or ``None``; a bigger one raises ``_TooLarge``."""
    read = _read_prefix(path, limit)
    if read is None:
        return None
    if read[1]:
        raise _TooLarge
    return read[0]


class PanelServer(ThreadingHTTPServer):
    """A threaded server that remembers which ``.mllc/`` root it serves."""

    daemon_threads = True

    def __init__(self, address: tuple[str, int], mllc_root: Path) -> None:
        super().__init__(address, PanelHandler)
        self.mllc_root = mllc_root


def make_server(mllc_root: Path | str, host: str, port: int) -> PanelServer:
    """Bind a panel server for the ``.mllc/`` root; ``port`` 0 picks a free one."""
    return PanelServer((host, port), Path(mllc_root))


class PanelHandler(BaseHTTPRequestHandler):
    server: PanelServer

    server_version = "mllc-ui"
    sys_version = ""

    # -- routing -------------------------------------------------------
    def do_GET(self) -> None:
        target = urlsplit(self.path)
        path = target.path
        if path == "/":
            self._send_static("index.html")
        elif path == "/api/seq":
            self._send_api(self._seq)
        elif path == "/api/state":
            self._send_api(self._state)
        elif path.startswith("/api/stage/"):
            self._send_stage_api(path[len("/api/stage/") :], stage_results.build_stage)
        elif path.startswith("/api/artifacts/"):
            self._send_stage_api(path[len("/api/artifacts/") :], stage_artifacts.build_artifacts)
        elif path.startswith("/api/artifact-content/"):
            self._send_artifact_content(path[len("/api/artifact-content/") :], parse_qs(target.query))
        elif path == "/api/timeline":
            self._send_api(self._timeline)
        elif path.startswith("/static/"):
            self._send_static(path[len("/static/") :])
        else:
            self._send_json(HTTPStatus.NOT_FOUND, {"status": "error", "message": "No existe esa ruta."})

    def __getattr__(self, name: str) -> Any:
        # Any other method the client invents (POST, PUT, DELETE, PATCH,
        # HEAD, OPTIONS, ...) lands here and is refused the same way.
        if name.startswith("do_"):
            return self._reject_method
        raise AttributeError(name)

    def _reject_method(self) -> None:
        self._send_json(
            HTTPStatus.METHOD_NOT_ALLOWED,
            {"status": "error", "message": "El panel es de solo lectura: solo acepta GET."},
            headers={"Allow": "GET"},
        )

    # -- api -----------------------------------------------------------
    def _seq(self) -> dict[str, Any]:
        snapshot = live_fingerprint.snapshot(self.server.mllc_root)
        return {"fingerprint": snapshot.token, "last_seq": snapshot.last_seq}

    def _state(self) -> dict[str, Any]:
        return state.build_state(self.server.mllc_root)

    def _timeline(self) -> dict[str, Any]:
        return timeline.build_timeline(self.server.mllc_root)

    def _send_stage_api(self, name: str, build: Callable[[Path, str], dict[str, Any]]) -> None:
        """Answer with ``build(root, name)`` for one of the seven stages, or ``404``."""
        if stages.is_stage(name):
            self._send_api(lambda: build(self.server.mllc_root, name))
        else:
            self._send_json(HTTPStatus.NOT_FOUND, {"status": "error", "message": "No existe esa etapa."})

    def _send_api(self, produce: Callable[[], dict[str, Any]]) -> None:
        try:
            payload = produce()
        except Exception as exc:  # the body never carries a traceback
            print(f"mllc-ui: cannot read the state: {exc!r}", file=sys.stderr)
            self._send_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"status": "error", "message": "No se pudo leer el estado de la iniciativa."},
            )
            return
        self._send_json(HTTPStatus.OK, payload)

    def _send_artifact_content(self, stage: str, query: dict[str, list[str]]) -> None:
        not_served = (HTTPStatus.NOT_FOUND, {"status": "error", "message": "No se sirve el contenido de ese archivo."})
        requested = query.get("path", [""])[0]
        if not stages.is_stage(stage) or not requested:
            self._send_json(*not_served)
            return
        headers: dict[str, str] = {}
        try:
            served = stage_artifacts.find_servable(self.server.mllc_root, stage, requested)
            if served is None:
                body = None
            elif artifact_types.is_truncated_on_the_server(served.path):
                body, headers = self._csv_preview(served.path)
            else:
                body = _read_regular_file(served.path, artifact_types.MAX_CONTENT_BYTES)
        except _TooLarge:
            self._send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"status": "error", "message": "El archivo es demasiado grande para mostrarlo."})
            return
        except Exception as exc:  # the body never carries a traceback
            print(f"mllc-ui: cannot read an artifact: {exc!r}", file=sys.stderr)
            body = None
        if served is None or body is None:
            self._send_json(*not_served)
            return
        self._send(
            HTTPStatus.OK, body, served.content_type, cache="no-store", headers=headers,
            policy=artifact_types.content_security_policy_for(served.path),
        )

    @staticmethod
    def _csv_preview(path: Path) -> tuple[bytes | None, dict[str, str]]:
        """The start of a table and the headers that say how much of it that is."""
        read = _read_prefix(path, artifact_types.CSV_MAX_BYTES)
        if read is None:
            return None, {}
        preview = csv_preview.cut(read[0], clipped=read[1])
        return preview.body, {
            "X-Mllc-Truncated": "true" if preview.truncated else "false",
            "X-Mllc-Lines-Shown": str(preview.lines),
        }

    # -- responses -----------------------------------------------------
    def _send_static(self, relative: str) -> None:
        candidate = (STATIC_DIR / relative).resolve()
        allowed = (
            _STATIC_PATH.fullmatch(relative) is not None
            and STATIC_DIR in candidate.parents
            and candidate.suffix in _CONTENT_TYPES
            and candidate.is_file()
        )
        if not allowed:
            self._send_json(HTTPStatus.NOT_FOUND, {"status": "error", "message": "No existe ese archivo."})
            return
        self._send(HTTPStatus.OK, candidate.read_bytes(), _CONTENT_TYPES[candidate.suffix], cache="no-cache")

    def _send_json(self, status: HTTPStatus, payload: dict[str, Any], headers: dict[str, str] | None = None) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8", cache="no-store", headers=headers)

    def _send(
        self,
        status: HTTPStatus,
        body: bytes,
        content_type: str,
        *,
        cache: str,
        headers: dict[str, str] | None = None,
        policy: str = _CONTENT_SECURITY_POLICY,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", policy)
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)
