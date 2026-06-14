from __future__ import annotations

from acrpg.core.types import PlayerConfig
from acrpg.workers.mock import MockWorker


class WorkerManager:
    def __init__(self):
        self._workers: dict[str, MockWorker] = {}

    def get_worker(self, player: PlayerConfig):
        if player.type == "human":
            raise RuntimeError("human players are driven by the UI")
        if player.id not in self._workers:
            self._workers[player.id] = MockWorker(player.id)
        return self._workers[player.id]

    def shutdown_all(self) -> None:
        self._workers.clear()

