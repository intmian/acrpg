from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from acrpg.core.bot import PromptBuilder, ScriptPolicy
from acrpg.core.game import GameEngine
from acrpg.games.avalon.bot import build_codex_prompt as build_avalon_prompt
from acrpg.games.avalon.bot import script_decide as avalon_script_decide
from acrpg.games.avalon.game import AvalonGame
from acrpg.games.texas_holdem.bot import build_codex_prompt as build_texas_prompt
from acrpg.games.texas_holdem.bot import script_decide as texas_script_decide
from acrpg.games.texas_holdem.game import TexasHoldemGame


@dataclass(frozen=True)
class GameModule:
    key: str
    label: str
    player_counts: tuple[int, ...]
    create_engine: Callable[[int | None], GameEngine]
    restore_engine: Callable[[dict[str, Any]], GameEngine]
    build_codex_prompt: PromptBuilder
    script_decide: ScriptPolicy


MODULES: dict[str, GameModule] = {
    "avalon": GameModule(
        key="avalon",
        label="Avalon",
        player_counts=(5, 6, 7, 8, 9, 10),
        create_engine=lambda seed=None: AvalonGame(seed=seed),
        restore_engine=AvalonGame.restore,
        build_codex_prompt=build_avalon_prompt,
        script_decide=avalon_script_decide,
    ),
    "texas_holdem": GameModule(
        key="texas_holdem",
        label="Texas Hold'em",
        player_counts=(2, 3, 4, 5, 6, 7, 8, 9, 10),
        create_engine=lambda seed=None: TexasHoldemGame(seed=seed),
        restore_engine=TexasHoldemGame.restore,
        build_codex_prompt=build_texas_prompt,
        script_decide=texas_script_decide,
    ),
}


def get_game_module(game: str) -> GameModule:
    try:
        return MODULES[game]
    except KeyError as exc:
        raise ValueError(f"unknown game: {game}") from exc


def create_game(game: str, seed: int | None = None) -> GameEngine:
    return get_game_module(game).create_engine(seed)


def restore_game(game: str, snapshot: dict[str, Any]) -> GameEngine:
    return get_game_module(game).restore_engine(snapshot)
