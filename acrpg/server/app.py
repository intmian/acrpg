from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading
import traceback
from urllib.parse import parse_qs, urlparse
import uuid

from acrpg.cli.admin import run_smoke
from acrpg.cli.player import jsonable
from acrpg.server.event_stream import events_since
from acrpg.server.roster_generator import generate_roster_with_codex
from acrpg.server.sessions import SessionStore


ROOT = Path(__file__).resolve().parents[2]
WEB_ROOT = ROOT / "web"
WEB_DIST = WEB_ROOT / "dist"
RUN_THREADS: dict[str, threading.Thread] = {}
RUN_ERRORS: dict[str, str] = {}
RUN_LOCK = threading.Lock()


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
                try:
                    options = _parse_run_options(query)
                    self._json(
                        run_smoke(
                            session_root,
                            **options,
                        )
                    )
                except ValueError as exc:
                    self._json_error(400, str(exc), code=_request_error_code(exc))
                except Exception as exc:
                    print(traceback.format_exc())
                    self._json_error(500, str(exc), code=exc.__class__.__name__)
                return

            if parsed.path == "/api/run/start":
                query = parse_qs(parsed.query)
                try:
                    options = _parse_run_options(query)
                    run_id = options["run_id"] or f"run_{uuid.uuid4().hex[:12]}"
                    options["run_id"] = run_id
                    with RUN_LOCK:
                        active = RUN_THREADS.get(run_id)
                        if active is not None and active.is_alive():
                            self._json_error(409, "run is already active", code="run_active")
                            return
                        RUN_ERRORS.pop(run_id, None)
                        thread = threading.Thread(
                            target=_run_background,
                            args=(session_root, dict(options)),
                            daemon=True,
                            name=f"acrpg-run-{run_id}",
                        )
                        RUN_THREADS[run_id] = thread
                        thread.start()
                    self._json({"run_id": run_id, "status": "started"})
                except ValueError as exc:
                    self._json_error(400, str(exc), code=_request_error_code(exc))
                return

            if parsed.path == "/api/roster/generate":
                query = parse_qs(parsed.query)
                try:
                    options = _parse_roster_options(query)
                    self._json(generate_roster_with_codex(session_root, **options))
                except ValueError as exc:
                    self._json_error(400, str(exc), code=_request_error_code(exc))
                except Exception as exc:
                    print(traceback.format_exc())
                    self._json_error(500, str(exc), code=exc.__class__.__name__)
                return

            if parsed.path.startswith("/api/runs/"):
                run_id = parsed.path.split("/")[3]
                payload = _run_status(session_root, run_id)
                if payload is None:
                    self._json_error(404, "run not found", code="run_not_found")
                    return
                self._json(payload)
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

        def _json_error(self, status: int, message: str, code: str = "error") -> None:
            payload = {"ok": False, "code": code, "error": message}
            data = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
            try:
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)
            except BrokenPipeError:
                return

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
            try:
                self.send_response(200)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)
            except BrokenPipeError:
                return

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


def _request_error_code(exc: ValueError) -> str:
    if str(exc) == "backend must be script-ai or codex-cli":
        return "invalid_backend"
    return "invalid_request"


def _parse_levels(raw: str) -> list[int]:
    return [int(part.strip()) for part in raw.split(",") if part.strip()]


def _parse_run_options(query: dict[str, list[str]]) -> dict:
    game = _first(query, "game", "avalon")
    seed_raw = _first(query, "seed")
    player_count = int(_first(query, "players", "5"))
    backend = _first(query, "backend", "script-ai")
    if backend == "mock":
        backend = "script-ai"
    if backend not in {"script-ai", "codex-cli"}:
        raise ValueError("backend must be script-ai or codex-cli")
    return {
        "seed": int(seed_raw) if seed_raw not in {None, ""} else None,
        "player_count": player_count,
        "levels": _parse_optional_ints(_first(query, "levels")),
        "model": _first(query, "model") or None,
        "thinking": _first(query, "thinking") or None,
        "game": game,
        "backend": backend,
        "theme": _first(query, "theme") or None,
        "setting": _first(query, "setting") or None,
        "run_id": _first(query, "run_id") or None,
        "names": _parse_optional_texts(_first(query, "names")),
        "chaos_values": _parse_optional_ints(_first(query, "chaos")),
        "styles": _parse_optional_texts(_first(query, "styles")),
        "personas": _parse_optional_texts(_first(query, "personas")),
        "talkativeness": _parse_optional_ints(_first(query, "talk")),
        "fallibility": _parse_optional_ints(_first(query, "fallibility")),
    }


def _parse_roster_options(query: dict[str, list[str]]) -> dict:
    game = _first(query, "game", "avalon")
    player_count = int(_first(query, "players", "5"))
    if player_count < 2 or player_count > 10:
        raise ValueError("players must be between 2 and 10")
    return {
        "game": game,
        "player_count": player_count,
        "model": _first(query, "model") or None,
        "thinking": _first(query, "thinking") or None,
    }


def _first(query: dict[str, list[str]], key: str, default: str | None = None) -> str | None:
    values = query.get(key)
    if not values:
        return default
    return values[0]


def _parse_optional_ints(raw: str | None) -> list[int] | None:
    if raw is None or not raw.strip():
        return None
    return _parse_levels(raw)


def _parse_optional_texts(raw: str | None) -> list[str] | None:
    if raw is None or raw == "":
        return None
    return [part.strip() for part in raw.split("|")]


def _run_background(session_root: Path, options: dict) -> None:
    run_id = options["run_id"]
    try:
        run_smoke(session_root, **options)
    except Exception as exc:
        print(traceback.format_exc())
        with RUN_LOCK:
            RUN_ERRORS[run_id] = str(exc)
    finally:
        with RUN_LOCK:
            if RUN_THREADS.get(run_id) is threading.current_thread():
                RUN_THREADS.pop(run_id, None)


def _run_status(session_root: Path, run_id: str):
    with RUN_LOCK:
        active = RUN_THREADS.get(run_id)
        is_active = active is not None and active.is_alive()
        run_error = RUN_ERRORS.get(run_id)

    store = SessionStore(session_root)
    for manifest_path in sorted(session_root.glob("*/manifest.json"), key=lambda path: path.stat().st_mtime, reverse=True):
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("config", {}).get("run_id") != run_id:
            continue
        session_id = manifest["id"]
        session_path = session_root / session_id
        summary_path = session_path / "summary.json"
        summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else None
        session = store.load_session(session_id)
        pending = session.game.pending()
        public_state = session.game.public_state()
        status = "complete" if summary else "running"
        if run_error and not summary:
            status = "error"
        return {
            "run_id": run_id,
            "session_id": session_id,
            "game": manifest["game"],
            "config": manifest.get("config", {}),
            "status": status,
            "error": run_error,
            "players": [jsonable(player) for player in session.players],
            "public_state": jsonable(public_state),
            "pending": {
                "request_id": pending.request_id,
                "action": pending.action,
                "waiting_for": list(pending.waiting_for),
                "collected": list(pending.collected),
                "parallel": pending.parallel,
            },
            "events": [jsonable(event) for event in store.read_events(session)],
            "observer_log": store.read_observer_log(session),
            "summary": summary,
        }
    if run_error:
        return {
            "run_id": run_id,
            "status": "error",
            "error": run_error,
            "events": [],
            "observer_log": [],
            "players": [],
            "public_state": {},
            "pending": None,
            "summary": None,
        }
    if is_active:
        return {
            "run_id": run_id,
            "status": "starting",
            "events": [],
            "observer_log": [],
            "players": [],
            "public_state": {},
            "pending": None,
            "summary": None,
        }
    return None


def _web_root() -> Path:
    if (WEB_DIST / "index.html").exists():
        return WEB_DIST
    return WEB_ROOT
