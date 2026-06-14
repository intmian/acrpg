from __future__ import annotations

from pathlib import Path

from acrpg.core.types import PlayerConfig
from acrpg.games.registry import get_game_module
from acrpg.workers.codex_cli import CodexCliWorker
from acrpg.workers.mock import MockWorker


class WorkerManager:
    def __init__(self, root: Path | None = None, model: str | None = None, thinking: str | None = None):
        self.root = Path(root or ".worker-workspaces")
        self.model = model
        self.thinking = thinking
        self.game: str | None = None
        self._workers: dict[str, object] = {}

    def set_game(self, game: str) -> None:
        self.game = game

    def get_worker(
        self,
        player: PlayerConfig,
        token: str | None = None,
        session_id: str | None = None,
    ):
        if player.type == "human":
            raise RuntimeError("human players are driven by the UI")
        if player.id not in self._workers:
            if player.type == "codex-cli":
                if token is None or session_id is None:
                    raise RuntimeError("codex-cli workers require token and session_id")
                module = get_game_module(self.game) if self.game else None
                self._workers[player.id] = CodexCliWorker(
                    player.id,
                    token,
                    session_id,
                    self.root,
                    model=self.model,
                    thinking=self.thinking,
                    player_config=player,
                    prompt_builder=module.build_codex_prompt if module else None,
                )
            else:
                module = get_game_module(self.game) if self.game else None
                self._workers[player.id] = MockWorker(
                    player.id,
                    script_policy=module.script_decide if module else None,
                )
        return self._workers[player.id]

    def shutdown_all(self) -> None:
        self._workers.clear()
