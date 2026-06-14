from __future__ import annotations

from pathlib import Path

from acrpg.core.types import PlayerConfig
from acrpg.workers.codex_cli import CodexCliWorker
from acrpg.workers.mock import MockWorker


class WorkerManager:
    def __init__(self, root: Path | None = None, model: str | None = None, thinking: str | None = None):
        self.root = Path(root or ".worker-workspaces")
        self.model = model
        self.thinking = thinking
        self._workers: dict[str, object] = {}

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
                self._workers[player.id] = CodexCliWorker(
                    player.id,
                    token,
                    session_id,
                    self.root,
                    model=self.model,
                    thinking=self.thinking,
                )
            else:
                self._workers[player.id] = MockWorker(player.id)
        return self._workers[player.id]

    def shutdown_all(self) -> None:
        self._workers.clear()
