from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading
from urllib.parse import parse_qs, urlparse

from acrpg.cli.admin import run_smoke
from acrpg.cli.player import jsonable
from acrpg.server.event_stream import events_since
from acrpg.server.sessions import SessionStore


ROOT = Path(__file__).resolve().parents[2]
WEB_ROOT = ROOT / "web"
WEB_DIST = WEB_ROOT / "dist"


class LocalAppServer:
    def __init__(self, host: str, port: int, session_root: Path):
        handler = _handler_factory(Path(session_root), _web_root())
        self._server = ThreadingHTTPServer((host, port), handler)
        self._thread: threading.Thread | None = None

    @property
    def port(self) -> int:
        return int(self._server.server_address[1])

    def start(self) -> None:
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=5)


def create_app_server(host: str, port: int, session_root: Path) -> LocalAppServer:
    return LocalAppServer(host, port, session_root)


def serve_forever(host: str, port: int, session_root: Path) -> None:
    server = create_app_server(host, port, session_root)
    print(f"http://{host}:{server.port}")
    try:
        server._server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.stop()


def _handler_factory(session_root: Path, web_root: Path):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/api/smoke":
                query = parse_qs(parsed.query)
                game = query["game"][0] if query.get("game") else "avalon"
                seed = int(query["seed"][0]) if query.get("seed") else None
                players = int(query["players"][0]) if query.get("players") else 5
                levels = _parse_levels(query["levels"][0]) if query.get("levels") else None
                backend = query["backend"][0] if query.get("backend") else "mock"
                if backend not in {"mock", "codex-cli"}:
                    self.send_error(400, "backend must be mock or codex-cli")
                    return
                model = query["model"][0] if query.get("model") else None
                thinking = query["thinking"][0] if query.get("thinking") else None
                self._json(
                    run_smoke(
                        session_root,
                        seed,
                        player_count=players,
                        levels=levels,
                        model=model,
                        thinking=thinking,
                        game=game,
                        backend=backend,
                    )
                )
                return

            if parsed.path.startswith("/api/sessions/") and parsed.path.endswith("/events"):
                session_id = parsed.path.split("/")[3]
                since = int(parse_qs(parsed.query).get("since", ["0"])[0])
                store = SessionStore(session_root)
                session = store.load_session(session_id)
                self._json(events_since(store.read_events(session), since))
                return

            if parsed.path.startswith("/api/sessions/") and parsed.path.endswith("/summary"):
                session_id = parsed.path.split("/")[3]
                summary_path = session_root / session_id / "summary.json"
                self._bytes(summary_path.read_bytes(), "application/json; charset=utf-8")
                return

            self._static(parsed.path, web_root)

        def log_message(self, format: str, *args) -> None:
            return

        def _json(self, payload) -> None:
            self._bytes(json.dumps(jsonable(payload), ensure_ascii=False, indent=2).encode("utf-8"), "application/json; charset=utf-8")

        def _static(self, path: str, root: Path) -> None:
            relative = "index.html" if path in {"", "/"} else path.lstrip("/")
            target = (root / relative).resolve()
            if root.resolve() not in target.parents and target != root.resolve():
                self.send_error(403)
                return
            if not target.exists() or target.is_dir():
                self.send_error(404)
                return
            content_type = _content_type(target)
            self._bytes(target.read_bytes(), content_type)

        def _bytes(self, data: bytes, content_type: str) -> None:
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

    return Handler


def _content_type(path: Path) -> str:
    if path.suffix == ".html":
        return "text/html; charset=utf-8"
    if path.suffix == ".css":
        return "text/css; charset=utf-8"
    if path.suffix == ".js":
        return "application/javascript; charset=utf-8"
    if path.suffix == ".svg":
        return "image/svg+xml"
    return "application/octet-stream"


def _parse_levels(raw: str) -> list[int]:
    return [int(part.strip()) for part in raw.split(",") if part.strip()]


def _web_root() -> Path:
    if (WEB_DIST / "index.html").exists():
        return WEB_DIST
    return WEB_ROOT
