"""Game plugin discovery for engine.games modules."""

from __future__ import annotations

from pathlib import Path

from engine.core import load_game_class


def list_games() -> list[str]:
    games_dir = Path(__file__).resolve().parent.parent / "engine" / "games"
    return sorted(
        path.stem
        for path in games_dir.glob("*.py")
        if path.stem != "__init__"
    )


def load_game(game_name: str):
    return load_game_class(game_name)
