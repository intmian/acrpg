from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

from acrpg.core.types import PlayerConfig
from acrpg.server.orchestrator import Orchestrator
from acrpg.server.sessions import SessionStore
from acrpg.workers.manager import WorkerManager


def default_mock_players(count: int = 5) -> list[PlayerConfig]:
    return [PlayerConfig(id=f"P{i}", name=f"P{i}", type="mock") for i in range(1, count + 1)]


def run_smoke(session_root: Path, seed: int | None, stop_after_start: bool = False) -> dict[str, Any]:
    store = SessionStore(session_root)
    players = default_mock_players()
    if stop_after_start:
        session = store.create_session("avalon", players, {}, seed=seed)
        pending = session.game.pending()
        return {
            "session_id": session.id,
            "game": session.game_name,
            "players": [asdict(player) for player in players],
            "tokens": dict(session.tokens),
            "pending": asdict(pending),
        }

    orchestrator = Orchestrator(store, WorkerManager())
    return orchestrator.run_to_completion("avalon", players, {}, seed=seed)

