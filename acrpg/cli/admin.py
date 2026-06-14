from __future__ import annotations

from dataclasses import asdict
import random
from pathlib import Path
from typing import Any

from acrpg.core.types import PlayerConfig
from acrpg.server.orchestrator import Orchestrator
from acrpg.server.sessions import SessionStore
from acrpg.workers.manager import WorkerManager


def default_players(
    count: int = 5,
    levels: list[int] | None = None,
    backend: str = "script-ai",
    names: list[str] | None = None,
    chaos_values: list[int] | None = None,
    styles: list[str] | None = None,
    personas: list[str] | None = None,
    talkativeness: list[int] | None = None,
    fallibility: list[int] | None = None,
) -> list[PlayerConfig]:
    _require_count("levels", levels, count)
    _require_count("names", names, count)
    _require_count("chaos", chaos_values, count)
    _require_count("styles", styles, count)
    _require_count("personas", personas, count)
    _require_count("talk", talkativeness, count)
    _require_count("fallibility", fallibility, count)

    resolved_levels = levels or [3 for _ in range(count)]
    resolved_chaos = chaos_values or [1 for _ in range(count)]
    resolved_talk = talkativeness or [3 for _ in range(count)]
    resolved_fallibility = fallibility or [2 for _ in range(count)]
    _validate_scale("AI levels", resolved_levels)
    _validate_scale("chaos", resolved_chaos)
    _validate_scale("talkativeness", resolved_talk)
    _validate_scale("fallibility", resolved_fallibility)
    _validate_chaos_distribution(resolved_chaos)

    return [
        PlayerConfig(
            id=f"P{i}",
            name=_value_or_default(names, i - 1, f"席位 {i}"),
            type=backend,
            strategy=resolved_levels[i - 1],
            chaos=resolved_chaos[i - 1],
            style=_value_or_default(styles, i - 1, None),
            persona=_value_or_default(personas, i - 1, ""),
            talkativeness=resolved_talk[i - 1],
            fallibility=resolved_fallibility[i - 1],
        )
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
    backend: str = "script-ai",
    theme: str | None = None,
    setting: str | None = None,
    run_id: str | None = None,
    names: list[str] | None = None,
    chaos_values: list[int] | None = None,
    styles: list[str] | None = None,
    personas: list[str] | None = None,
    talkativeness: list[int] | None = None,
    fallibility: list[int] | None = None,
) -> dict[str, Any]:
    store = SessionStore(session_root)
    resolved_backend = "script-ai" if backend == "mock" else backend
    if use_random_levels:
        levels = random_levels(player_count, seed)
    players = default_players(
        player_count,
        levels,
        backend=resolved_backend,
        names=names,
        chaos_values=chaos_values,
        styles=styles,
        personas=personas,
        talkativeness=talkativeness,
        fallibility=fallibility,
    )
    config: dict[str, Any] = {}
    if model or thinking:
        config["admin_ai"] = {"model": model or "", "thinking": thinking or ""}
    if theme:
        config["theme"] = theme
    if setting:
        config["setting"] = setting
    if run_id:
        config["run_id"] = run_id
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


def _require_count(name: str, values: list[Any] | None, count: int) -> None:
    if values is not None and len(values) != count:
        raise ValueError(f"{name} count must match player count")


def _validate_scale(name: str, values: list[int]) -> None:
    for value in values:
        if value < 1 or value > 5:
            raise ValueError(f"{name} must be between 1 and 5")


def _validate_chaos_distribution(values: list[int]) -> None:
    if sum(1 for value in values if value >= 4) > 1:
        raise ValueError("chaos 4-5 is limited to at most one player")
    if sum(1 for value in values if value >= 3) > 2:
        raise ValueError("chaos 3+ is limited to at most two players")


def _value_or_default(values: list[Any] | None, index: int, default: Any) -> Any:
    if values is None:
        return default
    value = values[index]
    if value is None or value == "":
        return default
    return value
