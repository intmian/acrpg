"""Game mod metadata contract for ACRPG."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class GameModInfo:
    name: str
    engine_module: str
    resources: list[str]
    strategy_dir: str
    player_count: dict[str, int]
    required_queries: list[str]

    def to_dict(self) -> dict:
        return asdict(self)


GAME_MODS = {
    "avalon": {
        "resources": [Path("阿瓦隆") / "rules.md", Path("阿瓦隆") / "roles.md"],
        "strategy_dir": Path("strategies") / "avalon",
        "player_count": {"min": 5, "max": 10},
    },
    "texas_holdem": {
        "resources": [Path("德州") / "rules.md", Path("德州") / "roles.md"],
        "strategy_dir": Path("strategies") / "texas_holdem",
        "player_count": {"min": 2, "max": 10},
    },
}


def get_game_info(game_name: str, repo_root: Path | None = None) -> GameModInfo:
    root = Path(repo_root or REPO_ROOT)
    spec = GAME_MODS.get(game_name)
    if spec is None:
        raise KeyError(f"unknown game: {game_name}")
    return GameModInfo(
        name=game_name,
        engine_module=str(root / "engine" / "games" / f"{game_name}.py"),
        resources=[str(path) for path in spec["resources"]],
        strategy_dir=str(spec["strategy_dir"]),
        player_count=dict(spec["player_count"]),
        required_queries=["pending_status", "observe"],
    )


def list_game_infos(repo_root: Path | None = None) -> list[GameModInfo]:
    return [get_game_info(name, repo_root=repo_root) for name in sorted(GAME_MODS)]
