from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any

from acrpg.core.events import append_event, read_events
from acrpg.core.ids import new_session_id, new_token
from acrpg.core.snapshots import read_snapshot, write_snapshot
from acrpg.core.types import Event, PlayerConfig
from acrpg.games.avalon.game import AvalonGame
from acrpg.games.texas_holdem.game import TexasHoldemGame


@dataclass
class GameSession:
    id: str
    path: Path
    game_name: str
    players: list[PlayerConfig]
    config: dict[str, Any]
    seed: int | None
    game: Any
    tokens: dict[str, str]


class SessionStore:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self._sessions: dict[str, GameSession] = {}

    def create_session(
        self,
        game: str,
        players: list[PlayerConfig],
        config: dict[str, Any],
        seed: int | None = None,
    ) -> GameSession:
        session_id = new_session_id()
        session_path = self.root / session_id
        session_path.mkdir(parents=True, exist_ok=False)
        engine = self._new_game(game, seed)
        engine.session_id = session_id
        tokens = {player.id: new_token(session_id, player.id) for player in players}
        session = GameSession(
            id=session_id,
            path=session_path,
            game_name=game,
            players=list(players),
            config=dict(config),
            seed=seed,
            game=engine,
            tokens=tokens,
        )
        self._sessions[session_id] = session
        result = engine.start(players, config, seed=seed)
        self.append_events(session, result.events)
        self.save_session(session)
        return session

    def load_session(self, session_id: str) -> GameSession:
        if session_id in self._sessions:
            return self._sessions[session_id]

        session_path = self.root / session_id
        manifest = self._read_json(session_path / "manifest.json")
        players = [PlayerConfig(**data) for data in self._read_json(session_path / "players.json")]
        snapshot = read_snapshot(session_path / "snapshot.json")
        engine = self._restore_game(manifest["game"], snapshot["state"])
        engine.session_id = session_id
        session = GameSession(
            id=session_id,
            path=session_path,
            game_name=manifest["game"],
            players=players,
            config=dict(manifest.get("config", {})),
            seed=manifest.get("seed"),
            game=engine,
            tokens=dict(manifest["tokens"]),
        )
        self._sessions[session_id] = session
        return session

    def find_by_token(self, token: str) -> tuple[GameSession, str] | None:
        for session in list(self._sessions.values()):
            for player_id, player_token in session.tokens.items():
                if player_token == token:
                    return session, player_id

        for manifest_path in self.root.glob("*/manifest.json"):
            manifest = self._read_json(manifest_path)
            for player_id, player_token in manifest.get("tokens", {}).items():
                if player_token == token:
                    return self.load_session(manifest["id"]), player_id
        return None

    def save_session(self, session: GameSession) -> None:
        self._write_json(
            session.path / "manifest.json",
            {
                "id": session.id,
                "game": session.game_name,
                "config": session.config,
                "seed": session.seed,
                "tokens": session.tokens,
            },
        )
        self._write_json(session.path / "players.json", [asdict(player) for player in session.players])
        write_snapshot(session.path / "snapshot.json", {"game": session.game_name, "state": session.game.snapshot()})

    def append_events(self, session: GameSession, events: list[Event]) -> None:
        for event in events:
            append_event(session.path / "events.jsonl", event)

    def read_events(self, session: GameSession) -> list[Event]:
        return read_events(session.path / "events.jsonl")

    def append_observer_record(self, session: GameSession, record: dict[str, Any]) -> None:
        records = self.read_observer_log(session)
        payload = {"seq": len(records) + 1, **record}
        with (session.path / "observer_log.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(payload, ensure_ascii=False) + "\n")

    def read_observer_log(self, session: GameSession) -> list[dict[str, Any]]:
        path = session.path / "observer_log.jsonl"
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def write_summary(self, session: GameSession, summary: dict[str, Any]) -> None:
        self._write_json(session.path / "summary.json", summary)

    def write_replay(self, session: GameSession, summary: dict[str, Any]) -> None:
        self._write_json(
            session.path / "replay.json",
            {
                "summary": summary,
                "events": [asdict(event) for event in self.read_events(session)],
                "observer_log": self.read_observer_log(session),
            },
        )

    def _new_game(self, game: str, seed: int | None) -> AvalonGame:
        if game == "avalon":
            return AvalonGame(seed=seed)
        if game == "texas_holdem":
            return TexasHoldemGame(seed=seed)
        raise ValueError(f"unknown game: {game}")

    def _restore_game(self, game: str, snapshot: dict[str, Any]) -> Any:
        if game == "avalon":
            return AvalonGame.restore(snapshot)
        if game == "texas_holdem":
            return TexasHoldemGame.restore(snapshot)
        raise ValueError(f"unknown game: {game}")

    @staticmethod
    def _write_json(path: Path, payload: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    @staticmethod
    def _read_json(path: Path) -> Any:
        return json.loads(path.read_text(encoding="utf-8"))
