from __future__ import annotations

from acrpg.core.types import EngineResult, Event, PlayerView
from acrpg.server.sessions import GameSession, SessionStore


class PermissionError(Exception):
    pass


class PlayerGateway:
    def __init__(self, store: SessionStore):
        self.store = store

    def view(self, token: str, request_id: str | None = None) -> PlayerView:
        session, player_id = self._resolve(token)
        return session.game.view_for(player_id, request_id)

    def events(self, token: str, since: int = 0) -> list[Event]:
        session, _ = self._resolve(token)
        return [event for event in self.store.read_events(session) if event.seq > since]

    def legal_actions(self, token: str, request_id: str) -> list[dict]:
        session, player_id = self._resolve(token)
        return session.game.legal_actions(player_id, request_id)

    def submit(
        self,
        token: str,
        request_id: str,
        decision: dict,
        message: str = "",
        thoughts: str = "",
    ) -> EngineResult:
        session, player_id = self._resolve(token)
        pending = session.game.pending()
        if player_id not in pending.waiting_for:
            raise PermissionError(f"{player_id} is not waiting for action")

        result = session.game.submit(player_id, request_id, decision, message)
        self.store.append_events(session, result.events)
        if message or thoughts:
            self.store.append_observer_record(
                session,
                {
                    "player": player_id,
                    "request_id": request_id,
                    "action": pending.action,
                    "decision": dict(decision),
                    "public_message": message,
                    "internal_thoughts": thoughts,
                },
            )
        self.store.save_session(session)
        return result

    def _resolve(self, token: str) -> tuple[GameSession, str]:
        resolved = self.store.find_by_token(token)
        if resolved is None:
            raise PermissionError("invalid player token")
        return resolved
