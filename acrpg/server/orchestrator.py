from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from typing import Any

from acrpg.core.types import PlayerConfig
from acrpg.server.gateway import PlayerGateway
from acrpg.server.sessions import SessionStore
from acrpg.workers.manager import WorkerManager


class Orchestrator:
    def __init__(self, store: SessionStore, worker_manager: WorkerManager):
        self.store = store
        self.worker_manager = worker_manager

    def run_to_completion(
        self,
        game: str,
        players: list[PlayerConfig],
        config: dict[str, Any],
        seed: int | None = None,
        max_steps: int = 300,
    ) -> dict[str, Any]:
        if hasattr(self.worker_manager, "set_game"):
            self.worker_manager.set_game(game)
        session = self.store.create_session(game=game, players=players, config=config, seed=seed)
        gateway = PlayerGateway(self.store)
        decision_count = 0
        last_game_over: dict[str, Any] | None = None

        for _ in range(max_steps):
            pending = session.game.pending()
            if not pending.waiting_for:
                break

            players_by_id = {player.id: player for player in session.players}
            responses = self._collect_responses(session, players_by_id, pending, gateway)
            for player_id, response in responses:
                result = gateway.submit(
                    session.tokens[player_id],
                    pending.request_id,
                    response["decision"],
                    response.get("message", ""),
                    thoughts=response.get("thoughts", ""),
                )
                decision_count += 1
                if result.game_over:
                    last_game_over = result.game_over
                    summary = self._summary(session.id, game, players, config, last_game_over, decision_count)
                    summary["event_count"] = len(self.store.read_events(session))
                    summary["observer_log"] = self.store.read_observer_log(session)
                    self.store.write_summary(session, summary)
                    self.store.write_replay(session, summary)
                    self.worker_manager.shutdown_all()
                    return summary

        raise RuntimeError(f"orchestrator exceeded max_steps={max_steps}")

    def _collect_responses(
        self,
        session,
        players_by_id: dict[str, PlayerConfig],
        pending,
        gateway: PlayerGateway,
    ) -> list[tuple[str, dict[str, Any]]]:
        player_ids = list(pending.waiting_for)
        jobs = []
        for player_id in player_ids:
            player = players_by_id[player_id]
            if player.type == "human":
                raise RuntimeError("run_to_completion cannot drive human players")
            worker = self.worker_manager.get_worker(player, session.tokens[player_id], session.id)
            jobs.append((player_id, worker, session.tokens[player_id]))

        if not pending.parallel or len(jobs) <= 1:
            return [
                (player_id, worker.decide(gateway, token, pending.request_id))
                for player_id, worker, token in jobs
            ]

        with ThreadPoolExecutor(max_workers=len(jobs)) as executor:
            futures = [
                executor.submit(worker.decide, gateway, token, pending.request_id)
                for _, worker, token in jobs
            ]
            return [(player_id, future.result()) for (player_id, _, _), future in zip(jobs, futures)]

    def _summary(
        self,
        session_id: str,
        game: str,
        players: list[PlayerConfig],
        config: dict[str, Any],
        game_over: dict[str, Any],
        decision_count: int,
    ) -> dict[str, Any]:
        return {
            "session_id": session_id,
            "game": game,
            "players": [asdict(player) for player in players],
            "config": dict(config),
            "winner": game_over["winner"],
            "result": game_over,
            "decision_count": decision_count,
            "event_count": 0,
            "observer_log": [],
        }
