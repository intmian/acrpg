from __future__ import annotations

from dataclasses import asdict
import random
from pathlib import Path
from typing import Any

from acrpg.core.types import PlayerConfig
from acrpg.server.orchestrator import Orchestrator
from acrpg.server.sessions import SessionStore
from acrpg.workers.manager import WorkerManager


def default_players(count: int = 5, levels: list[int] | None = None, backend: str = "mock") -> list[PlayerConfig]:
    if levels is not None and len(levels) != count:
        raise ValueError("levels count must match player count")
    resolved = levels or [3 for _ in range(count)]
    for level in resolved:
        if level < 1 or level > 5:
            raise ValueError("AI levels must be between 1 and 5")
    return [
        PlayerConfig(id=f"P{i}", name=f"P{i}", type=backend, strategy=resolved[i - 1])
        for i in range(1, count + 1)
    ]


def random_levels(count: int, seed: int | None) -> list[int]:
    rng = random.Random(seed)
    return [rng.randint(1, 5) for _ in range(count)]


def run_smoke(
    session_root: Path,
    seed: int | None,
    stop_after_start: bool = False,
    player_count: int = 5,
    levels: list[int] | None = None,
    use_random_levels: bool = False,
    model: str | None = None,
    thinking: str | None = None,
    game: str = "avalon",
    backend: str = "mock",
) -> dict[str, Any]:
    store = SessionStore(session_root)
    if use_random_levels:
        levels = random_levels(player_count, seed)
    players = default_players(player_count, levels, backend=backend)
    config: dict[str, Any] = {}
    if model or thinking:
        config["admin_ai"] = {"model": model or "", "thinking": thinking or ""}
    if stop_after_start:
        session = store.create_session(game, players, config, seed=seed)
        pending = session.game.pending()
        return {
            "session_id": session.id,
            "game": session.game_name,
            "players": [asdict(player) for player in players],
            "config": config,
            "tokens": dict(session.tokens),
            "pending": asdict(pending),
        }

    orchestrator = Orchestrator(store, WorkerManager(model=model, thinking=thinking))
    return orchestrator.run_to_completion(game, players, config, seed=seed)
