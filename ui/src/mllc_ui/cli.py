"""The ``mllc-ui`` command: serve the tracking panel for one ``.mllc/`` root."""

from __future__ import annotations

import argparse
from importlib.metadata import version as _installed_version
import shutil
import signal
import sys
import tempfile
from pathlib import Path
from typing import Sequence

from mllc_ui.demo import build_demo_project
from mllc_ui.server import make_server

DEFAULT_ROOT = Path(".mllc")
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765

_LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost"}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mllc-ui",
        description="Panel de seguimiento de solo lectura para una iniciativa MLLC.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"mllc-ui {_installed_version('mllc-ui')}",
    )
    source = parser.add_mutually_exclusive_group()
    source.add_argument(
        "--root",
        type=Path,
        default=DEFAULT_ROOT,
        help="directorio .mllc/ a mostrar (por defecto ./.mllc)",
    )
    source.add_argument(
        "--demo",
        action="store_true",
        help="levanta un proyecto demo temporal en lugar de --root",
    )
    parser.add_argument("--host", default=DEFAULT_HOST, help=f"dirección de escucha (por defecto {DEFAULT_HOST})")
    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_PORT,
        help=f"puerto de escucha; 0 elige uno libre (por defecto {DEFAULT_PORT})",
    )
    return parser


def _stop_on_sigterm(signum: int, frame: object) -> None:
    raise KeyboardInterrupt


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not 0 <= args.port <= 65535:
        print("mllc-ui: el puerto debe estar entre 0 y 65535.", file=sys.stderr)
        return 2

    demo_dir: Path | None = None
    try:
        if args.demo:
            demo_dir = Path(tempfile.mkdtemp(prefix="mllc-ui-demo-"))
            root = build_demo_project(demo_dir / "proyecto") / ".mllc"
        else:
            root = args.root
        try:
            server = make_server(root, args.host, args.port)
        except OSError as exc:
            print(f"mllc-ui: no se pudo escuchar en {args.host}:{args.port}: {exc.strerror or exc}", file=sys.stderr)
            return 1

        if args.host not in _LOOPBACK_HOSTS:
            print(
                f"mllc-ui: aviso: el panel escucha en {args.host} y no tiene autenticación; "
                "cualquiera que llegue a esa dirección puede ver tu iniciativa.",
                file=sys.stderr,
            )
        host, port = server.server_address[:2]
        shown_host = f"[{host}]" if ":" in host else host
        print(f"Panel de seguimiento en http://{shown_host}:{port}/  (Ctrl+C para detener)", flush=True)
        if demo_dir is not None:
            print("Mostrando un proyecto demo temporal; se elimina al detener el panel.", flush=True)

        signal.signal(signal.SIGTERM, _stop_on_sigterm)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return 0
    finally:
        if demo_dir is not None:
            shutil.rmtree(demo_dir, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
