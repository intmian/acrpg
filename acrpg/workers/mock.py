from __future__ import annotations

from acrpg.core.bot import ScriptPolicy
from acrpg.games.registry import get_game_module
from acrpg.server.gateway import PlayerGateway


class MockWorker:
    def __init__(self, player_id: str, script_policy: ScriptPolicy | None = None):
        self.player_id = player_id
        self.script_policy = script_policy

    def decide(self, gateway: PlayerGateway, token: str, request_id: str) -> dict:
        view = gateway.view(token, request_id)
        policy = self.script_policy or get_game_module(view.public["game"]).script_decide
        return policy(self.player_id, view)
