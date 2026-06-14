# External AI Orchestrator Rewrite Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebuild ACRPG as an independent local web board-game framework with deterministic game engines, permissioned player gateway APIs, mock AI workers, and a Codex CLI worker adapter boundary.

**Architecture:** Replace the old bridge/subagent-file design with focused modules under `acrpg/core`, `acrpg/games`, `acrpg/server`, `acrpg/workers`, and `acrpg/cli`. The first executable path is Avalon with mock workers end-to-end; Codex CLI support is implemented as a managed process adapter with clear failure behavior when no machine-stable CLI is available.

**Tech Stack:** Python 3.11 standard library for the server and CLI, `unittest` tests, JSONL session storage, static HTML/CSS/JS frontend served by the Python app.

---

## File Structure

- Replace package entrypoints:
  - `acrpg/__main__.py`: delegates to the new CLI.
  - `acrpg/cli/main.py`: top-level argparse commands.
  - `acrpg/cli/player.py`: token-based player commands.
  - `acrpg/cli/admin.py`: server and smoke-run commands.
- Create core primitives:
  - `acrpg/core/types.py`: dataclasses for players, events, pending state, engine results, and views.
  - `acrpg/core/events.py`: JSONL event helpers.
  - `acrpg/core/ids.py`: IDs and token generation.
  - `acrpg/core/snapshots.py`: snapshot read/write helpers.
  - `acrpg/core/game.py`: engine protocol and registry.
- Create game implementation:
  - `acrpg/games/avalon/game.py`: deterministic Avalon engine.
  - `acrpg/games/avalon/rules.md`, `roles.md`: migrated rule resources.
  - `acrpg/games/texas_holdem/rules.md`, `roles.md`: migrated docs only in this pass.
- Create runtime:
  - `acrpg/server/sessions.py`: session storage and manifest management.
  - `acrpg/server/gateway.py`: token-scoped player API.
  - `acrpg/server/orchestrator.py`: game loop and worker coordination.
  - `acrpg/server/app.py`: local HTTP API and static UI server.
  - `acrpg/server/websocket.py`: small event-stream abstraction using polling/SSE-compatible responses.
- Create workers:
  - `acrpg/workers/base.py`: worker interface.
  - `acrpg/workers/mock.py`: deterministic mock player.
  - `acrpg/workers/codex_cli.py`: external Codex CLI process adapter.
  - `acrpg/workers/manager.py`: worker lifecycle.
- Create web UI:
  - `web/index.html`
  - `web/styles.css`
  - `web/app.js`
- Replace tests:
  - `tests/test_core_events.py`
  - `tests/test_avalon_engine.py`
  - `tests/test_gateway.py`
  - `tests/test_orchestrator.py`
  - `tests/test_cli_player.py`
  - `tests/test_server_app.py`

## Task 1: Repository Cleanup and Package Skeleton

**Files:**
- Modify: `.gitignore`
- Modify: `pyproject.toml`
- Modify: `acrpg/__main__.py`
- Create: `acrpg/cli/__init__.py`
- Create: `acrpg/core/__init__.py`
- Create: `acrpg/games/__init__.py`
- Create: `acrpg/games/avalon/__init__.py`
- Create: `acrpg/server/__init__.py`
- Create: `acrpg/workers/__init__.py`
- Remove from the working tree: old `engine/`, old `skills/`, old runtime `sessions/`, old tests, caches, and bridge logs.
- Test: `tests/test_package_entrypoint.py`

- [ ] **Step 1: Write the failing package entrypoint test**

```python
from acrpg.cli.main import build_parser


def test_cli_parser_exposes_new_commands():
    parser = build_parser()
    commands = parser._subparsers._group_actions[0].choices
    assert {"serve", "smoke", "player"}.issubset(commands)
```

- [ ] **Step 2: Run the test and verify it fails**

Run: `python -m unittest tests/test_package_entrypoint.py -v`

Expected: fail because `acrpg.cli.main` does not exist.

- [ ] **Step 3: Create the skeleton modules and parser**

Create `acrpg/cli/main.py` with:

```python
from __future__ import annotations

import argparse


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="acrpg")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("serve")
    sub.add_parser("smoke")
    player = sub.add_parser("player")
    player_sub = player.add_subparsers(dest="player_command", required=True)
    player_sub.add_parser("view")
    player_sub.add_parser("events")
    player_sub.add_parser("legal-actions")
    player_sub.add_parser("submit")
    return parser


def main(argv: list[str] | None = None) -> int:
    build_parser().parse_args(argv)
    return 0
```

Update `acrpg/__main__.py` to call `acrpg.cli.main.main`.

- [ ] **Step 4: Run the test and verify it passes**

Run: `python -m unittest tests/test_package_entrypoint.py -v`

Expected: pass.

- [ ] **Step 5: Commit**

```powershell
git add .
git commit -m "chore: reset package skeleton for orchestrator rewrite"
```

## Task 2: Core Types, Events, IDs, and Snapshots

**Files:**
- Create: `acrpg/core/types.py`
- Create: `acrpg/core/events.py`
- Create: `acrpg/core/ids.py`
- Create: `acrpg/core/snapshots.py`
- Test: `tests/test_core_events.py`

- [ ] **Step 1: Write failing tests for event and snapshot persistence**

```python
from pathlib import Path

from acrpg.core.events import append_event, read_events
from acrpg.core.ids import new_session_id, new_token
from acrpg.core.snapshots import read_snapshot, write_snapshot
from acrpg.core.types import Event


def test_event_jsonl_round_trip(tmp_path: Path):
    event = Event(seq=1, type="session_started", data={"game": "avalon"})
    append_event(tmp_path / "events.jsonl", event)
    assert read_events(tmp_path / "events.jsonl") == [event]


def test_snapshot_round_trip(tmp_path: Path):
    write_snapshot(tmp_path / "snapshot.json", {"phase": "team_building"})
    assert read_snapshot(tmp_path / "snapshot.json") == {"phase": "team_building"}


def test_ids_are_prefixed_and_distinct():
    assert new_session_id().startswith("sess_")
    assert new_token("sess_a", "P1").startswith("tok_")
    assert new_token("sess_a", "P1") != new_token("sess_a", "P1")
```

- [ ] **Step 2: Run the tests and verify they fail**

Run: `python -m unittest tests/test_core_events.py -v`

Expected: fail because core modules do not exist.

- [ ] **Step 3: Implement dataclasses and JSON helpers**

Use frozen dataclasses for `Event`, `PlayerConfig`, `PendingState`, `PlayerView`, `EngineResult`, and plain JSON serialization through `asdict`.

- [ ] **Step 4: Run the tests and verify they pass**

Run: `python -m unittest tests/test_core_events.py -v`

Expected: pass.

- [ ] **Step 5: Commit**

```powershell
git add acrpg/core tests/test_core_events.py
git commit -m "feat: add core event and snapshot primitives"
```

## Task 3: Avalon Engine Protocol

**Files:**
- Create: `acrpg/core/game.py`
- Create: `acrpg/games/avalon/game.py`
- Copy resource content into: `acrpg/games/avalon/rules.md`
- Copy resource content into: `acrpg/games/avalon/roles.md`
- Test: `tests/test_avalon_engine.py`

- [ ] **Step 1: Write failing engine behavior tests**

```python
from acrpg.core.types import PlayerConfig
from acrpg.games.avalon.game import AvalonGame


def players(n=5):
    return [PlayerConfig(id=f"P{i}", name=f"P{i}", type="mock") for i in range(1, n + 1)]


def test_avalon_start_creates_pending_leader_request():
    game = AvalonGame(seed=123)
    result = game.start(players(), {})
    pending = game.pending()
    assert result.events
    assert pending.action == "nominate_team"
    assert len(pending.waiting_for) == 1
    view = game.view_for(pending.waiting_for[0], pending.request_id)
    assert view.private["role_key"]
    assert view.public["phase"] == "team_building"
    assert view.legal_actions[0]["action"] == "nominate_team"


def test_avalon_rejects_private_leak_between_players():
    game = AvalonGame(seed=123)
    game.start(players(), {})
    p1 = game.players[0].id
    view = game.view_for(p1)
    assert set(view.private) == {"role_key", "role", "side", "knowledge"}
    assert "player_roles" not in view.public


def test_avalon_snapshot_restore_preserves_pending_request():
    game = AvalonGame(seed=123)
    game.start(players(), {})
    request_id = game.pending().request_id
    restored = AvalonGame.restore(game.snapshot())
    assert restored.pending().request_id == request_id
```

- [ ] **Step 2: Run the tests and verify they fail**

Run: `python -m unittest tests/test_avalon_engine.py -v`

Expected: fail because `AvalonGame` does not exist.

- [ ] **Step 3: Implement the Avalon engine**

Implement the state machine for `nominate_team`, `discuss`, `vote_team`, `quest_card`, and `assassinate`. Port role distribution and night knowledge rules from the old engine, but expose only the new protocol methods.

- [ ] **Step 4: Run the engine tests**

Run: `python -m unittest tests/test_avalon_engine.py -v`

Expected: pass.

- [ ] **Step 5: Commit**

```powershell
git add acrpg/core/game.py acrpg/games/avalon tests/test_avalon_engine.py
git commit -m "feat: implement avalon engine protocol"
```

## Task 4: Session Store and Player Gateway

**Files:**
- Create: `acrpg/server/sessions.py`
- Create: `acrpg/server/gateway.py`
- Test: `tests/test_gateway.py`

- [ ] **Step 1: Write failing gateway permission tests**

```python
from acrpg.core.types import PlayerConfig
from acrpg.server.gateway import PlayerGateway, PermissionError
from acrpg.server.sessions import SessionStore


def make_session(tmp_path):
    store = SessionStore(tmp_path)
    session = store.create_session(
        game="avalon",
        players=[PlayerConfig(id=f"P{i}", name=f"P{i}", type="mock") for i in range(1, 6)],
        config={},
        seed=123,
    )
    return store, session


def test_gateway_returns_only_bound_player_view(tmp_path):
    store, session = make_session(tmp_path)
    gateway = PlayerGateway(store)
    token = session.tokens["P1"]
    view = gateway.view(token)
    assert view.player_id == "P1"
    assert "player_roles" not in view.public


def test_gateway_rejects_wrong_token_for_submit(tmp_path):
    store, session = make_session(tmp_path)
    gateway = PlayerGateway(store)
    bad = session.tokens["P2"]
    request_id = session.game.pending().request_id
    try:
        gateway.submit(bad, request_id, {"action": "nominate_team", "team": ["P1", "P2"]}, "")
    except PermissionError as exc:
        assert "not waiting" in str(exc)
    else:
        raise AssertionError("expected PermissionError")
```

- [ ] **Step 2: Run the tests and verify they fail**

Run: `python -m unittest tests/test_gateway.py -v`

Expected: fail because session and gateway modules do not exist.

- [ ] **Step 3: Implement session store and gateway**

Session store creates `manifest.json`, `players.json`, `events.jsonl`, `snapshot.json`, and per-player tokens. Gateway resolves tokens, calls engine `view_for`, `legal_actions`, and `submit`, then persists events and snapshot.

- [ ] **Step 4: Run gateway tests**

Run: `python -m unittest tests/test_gateway.py -v`

Expected: pass.

- [ ] **Step 5: Commit**

```powershell
git add acrpg/server/sessions.py acrpg/server/gateway.py tests/test_gateway.py
git commit -m "feat: add permissioned player gateway"
```

## Task 5: Mock Worker, Worker Manager, and Orchestrator

**Files:**
- Create: `acrpg/workers/base.py`
- Create: `acrpg/workers/mock.py`
- Create: `acrpg/workers/manager.py`
- Create: `acrpg/server/orchestrator.py`
- Test: `tests/test_orchestrator.py`

- [ ] **Step 1: Write failing orchestrator end-to-end test**

```python
from acrpg.core.types import PlayerConfig
from acrpg.server.orchestrator import Orchestrator
from acrpg.server.sessions import SessionStore
from acrpg.workers.manager import WorkerManager


def test_mock_workers_finish_avalon_session(tmp_path):
    store = SessionStore(tmp_path)
    players = [PlayerConfig(id=f"P{i}", name=f"P{i}", type="mock") for i in range(1, 6)]
    orchestrator = Orchestrator(store, WorkerManager())
    summary = orchestrator.run_to_completion("avalon", players, {}, seed=123, max_steps=300)
    assert summary["winner"] in {"blue", "red"}
    assert summary["decision_count"] > 0
    assert (tmp_path / summary["session_id"] / "summary.json").exists()
    assert (tmp_path / summary["session_id"] / "replay.json").exists()
```

- [ ] **Step 2: Run the test and verify it fails**

Run: `python -m unittest tests/test_orchestrator.py -v`

Expected: fail because orchestrator and workers do not exist.

- [ ] **Step 3: Implement mock decisions and orchestration**

Mock worker chooses valid deterministic actions from gateway legal actions: nominate the first required players, pass discussion with a short message, approve teams, play fail for red quest members, play success otherwise, assassinate the first legal target.

- [ ] **Step 4: Run orchestrator tests**

Run: `python -m unittest tests/test_orchestrator.py -v`

Expected: pass.

- [ ] **Step 5: Commit**

```powershell
git add acrpg/workers acrpg/server/orchestrator.py tests/test_orchestrator.py
git commit -m "feat: run avalon sessions with mock workers"
```

## Task 6: Player CLI and Smoke Command

**Files:**
- Modify: `acrpg/cli/main.py`
- Create: `acrpg/cli/player.py`
- Create: `acrpg/cli/admin.py`
- Test: `tests/test_cli_player.py`

- [ ] **Step 1: Write failing CLI tests**

```python
import json

from acrpg.cli.main import main


def test_smoke_command_writes_summary(tmp_path, capsys):
    code = main(["smoke", "--session-root", str(tmp_path), "--seed", "123"])
    out = capsys.readouterr().out
    assert code == 0
    summary = json.loads(out)
    assert summary["winner"] in {"blue", "red"}


def test_player_view_command_outputs_bound_view(tmp_path, capsys):
    code = main(["smoke", "--session-root", str(tmp_path), "--seed", "123", "--stop-after-start"])
    assert code == 0
```

- [ ] **Step 2: Run the tests and verify they fail**

Run: `python -m unittest tests/test_cli_player.py -v`

Expected: fail because commands are stubs.

- [ ] **Step 3: Implement smoke and player command wiring**

`smoke` runs Avalon with five mock players. `player` subcommands read `--session-root` and `--token`, load the session, and print JSON for view/events/legal-actions or submit a response file.

- [ ] **Step 4: Run CLI tests**

Run: `python -m unittest tests/test_cli_player.py -v`

Expected: pass.

- [ ] **Step 5: Commit**

```powershell
git add acrpg/cli tests/test_cli_player.py
git commit -m "feat: add smoke and player cli commands"
```

## Task 7: Local Web Server and Static UI

**Files:**
- Create: `acrpg/server/app.py`
- Create: `acrpg/server/websocket.py`
- Create: `web/index.html`
- Create: `web/styles.css`
- Create: `web/app.js`
- Test: `tests/test_server_app.py`

- [ ] **Step 1: Write failing server tests**

```python
import json
from urllib.request import urlopen

from acrpg.server.app import create_app_server


def test_app_server_serves_index_and_smoke_api(tmp_path):
    server = create_app_server("127.0.0.1", 0, tmp_path)
    server.start()
    try:
        base = f"http://127.0.0.1:{server.port}"
        html = urlopen(base + "/", timeout=5).read().decode("utf-8")
        assert "ACRPG" in html
        payload = urlopen(base + "/api/smoke?seed=123", timeout=10).read()
        summary = json.loads(payload)
        assert summary["winner"] in {"blue", "red"}
    finally:
        server.stop()
```

- [ ] **Step 2: Run the test and verify it fails**

Run: `python -m unittest tests/test_server_app.py -v`

Expected: fail because server app does not exist.

- [ ] **Step 3: Implement HTTP server**

Use `http.server.ThreadingHTTPServer`. Serve static files from `web/`. Implement `/api/smoke`, `/api/sessions`, `/api/sessions/<id>/events`, and `/api/sessions/<id>/summary`.

- [ ] **Step 4: Implement UI**

The first screen is the usable game table: create/run controls, player/status panel, public event log, and summary panel. It calls `/api/smoke` for a complete mock game and renders events and result.

- [ ] **Step 5: Run server tests**

Run: `python -m unittest tests/test_server_app.py -v`

Expected: pass.

- [ ] **Step 6: Commit**

```powershell
git add acrpg/server/app.py acrpg/server/websocket.py web tests/test_server_app.py
git commit -m "feat: add local web server and ui"
```

## Task 8: Codex CLI Worker Adapter

**Files:**
- Create: `acrpg/workers/codex_cli.py`
- Modify: `acrpg/workers/manager.py`
- Test: `tests/test_codex_cli_worker.py`

- [ ] **Step 1: Write failing adapter tests**

```python
from acrpg.workers.codex_cli import CodexCliWorker


def test_codex_cli_worker_builds_isolated_workspace(tmp_path):
    worker = CodexCliWorker(player_id="P1", token="tok_x", session_id="sess_x", root=tmp_path, command=["codex"])
    prompt = worker.build_initial_prompt()
    assert "tok_x" in prompt
    assert "acrpg player view" in prompt
    assert tmp_path.joinpath("P1").exists()
```

- [ ] **Step 2: Run the test and verify it fails**

Run: `python -m unittest tests/test_codex_cli_worker.py -v`

Expected: fail because adapter does not exist.

- [ ] **Step 3: Implement adapter boundary**

Implement workspace creation, prompt generation, command construction, lifecycle status, and explicit `RuntimeError` when asked to run without a stable interactive command mode configured. Do not let this adapter read global session data.

- [ ] **Step 4: Run adapter tests**

Run: `python -m unittest tests/test_codex_cli_worker.py -v`

Expected: pass.

- [ ] **Step 5: Commit**

```powershell
git add acrpg/workers/codex_cli.py acrpg/workers/manager.py tests/test_codex_cli_worker.py
git commit -m "feat: add codex cli worker adapter boundary"
```

## Task 9: Final Cleanup and Verification

**Files:**
- Modify: `.gitignore`
- Modify: `README.md`
- Modify: `pyproject.toml`
- Modify: tests as needed for renamed modules.

- [ ] **Step 1: Remove old tracked runtime artifacts**

Run:

```powershell
git rm -r engine skills sessions .game_observations
git rm -f bridge_combined.log bridge_stdout.log bridge_stderr.log bot_response.json config.json players.json .real_avalon_session_path .real_texas_session_path
```

Expected: old architecture and runtime files removed from the branch.

- [ ] **Step 2: Update `.gitignore`**

Ignore runtime outputs, caches, logs, and frontend build artifacts.

- [ ] **Step 3: Run all tests**

Run: `python -m unittest discover -v`

Expected: all tests pass.

- [ ] **Step 4: Run smoke command**

Run: `python -m acrpg smoke --seed 123`

Expected: JSON summary with `winner`, `session_id`, `decision_count`, and `event_count`.

- [ ] **Step 5: Start local server**

Run: `python -m acrpg serve --host 127.0.0.1 --port 8765`

Expected: server prints `http://127.0.0.1:8765` and responds to `/`.

- [ ] **Step 6: Commit final cleanup**

```powershell
git add .
git commit -m "chore: finalize orchestrator rewrite"
```

## Self-Review

- Spec coverage: engine protocol, gateway permissions, orchestrator flow, mock worker, Codex CLI adapter boundary, session store, UI, cleanup, and verification are covered.
- No placeholders: the plan contains no TBD markers and every task has exact files, tests, commands, and expected results.
- Type consistency: `PlayerConfig`, `Event`, `PendingState`, `PlayerView`, and `EngineResult` are introduced in Task 2 and used consistently later.

