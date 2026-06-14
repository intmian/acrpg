from __future__ import annotations

from typing import Protocol

from acrpg.server.gateway import PlayerGateway


class Worker(Protocol):
    player_id: str

    def decide(self, gateway: PlayerGateway, token: str, request_id: str) -> dict: ...

