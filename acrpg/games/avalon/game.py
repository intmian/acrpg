from __future__ import annotations

import copy
import random
from typing import Any

from acrpg.core.ids import new_request_id
from acrpg.core.types import EngineResult, Event, PendingState, PlayerConfig, PlayerView, public_player_profile


ROLE_CONFIG = {
    5: {
        "blue": ["merlin", "percival", "loyal_servant"],
        "red": ["morgana", "assassin"],
        "quest_sizes": [2, 3, 2, 3, 3],
        "protected_quest": None,
    },
    6: {
        "blue": ["merlin", "percival", "loyal_servant", "loyal_servant"],
        "red": ["morgana", "assassin"],
        "quest_sizes": [2, 3, 4, 3, 4],
        "protected_quest": None,
    },
    7: {
        "blue": ["merlin", "percival", "loyal_servant", "loyal_servant"],
        "red": ["morgana", "assassin", "oberon"],
        "quest_sizes": [2, 3, 3, 4, 4],
        "protected_quest": 4,
    },
    8: {
        "blue": ["merlin", "percival", "loyal_servant", "loyal_servant", "loyal_servant"],
        "red": ["morgana", "assassin", "minion"],
        "quest_sizes": [3, 4, 4, 5, 5],
        "protected_quest": 4,
    },
    9: {
        "blue": ["merlin", "percival", "loyal_servant", "loyal_servant", "loyal_servant", "loyal_servant"],
        "red": ["morgana", "assassin", "mordred"],
        "quest_sizes": [3, 4, 4, 5, 5],
        "protected_quest": 4,
    },
    10: {
        "blue": ["merlin", "percival", "loyal_servant", "loyal_servant", "loyal_servant", "loyal_servant"],
        "red": ["morgana", "assassin", "mordred", "oberon"],
        "quest_sizes": [3, 4, 4, 5, 5],
        "protected_quest": 4,
    },
}

ROLE_NAMES = {
    "merlin": "梅林",
    "percival": "帕西瓦尔",
    "loyal_servant": "忠臣",
    "morgana": "莫甘娜",
    "assassin": "刺客",
    "mordred": "莫德雷德",
    "oberon": "奥伯伦",
    "minion": "爪牙",
}

RED_ROLES = {"morgana", "assassin", "mordred", "oberon", "minion"}
BLUE_ROLES = {"merlin", "percival", "loyal_servant"}


class AvalonGame:
    def __init__(self, seed: int | None = None):
        self.seed = seed
        self.rng = random.Random(seed)
        self.session_id = ""
        self.players: list[PlayerConfig] = []
        self.config: dict[str, Any] = {}
        self.player_roles: dict[str, str] = {}
        self.player_sides: dict[str, str] = {}
        self.quest_sizes: list[int] = []
        self.protected_quest: int | None = None
        self.phase = "setup"
        self.round = 1
        self.attempt = 1
        self.leader_idx = 0
        self.reject_count = 0
        self.current_team: list[str] = []
        self.score = {"blue": 0, "red": 0}
        self.quest_history: list[dict[str, Any]] = []
        self.vote_history: list[dict[str, Any]] = []
        self.chat_log: list[dict[str, Any]] = []
        self._pending_action = ""
        self._pending_players: list[str] = []
        self._pending_decisions: dict[str, dict[str, Any]] = {}
        self._request_id = ""
        self._event_seq = 0

    def start(self, players: list[PlayerConfig], config: dict, seed: int | None = None) -> EngineResult:
        if seed is not None:
            self.seed = seed
            self.rng = random.Random(seed)
        if len(players) not in ROLE_CONFIG:
            raise ValueError(f"avalon supports 5-10 players, got {len(players)}")

        self.players = list(players)
        self.config = dict(config)
        cfg = ROLE_CONFIG[len(players)]
        self.quest_sizes = list(cfg["quest_sizes"])
        self.protected_quest = cfg["protected_quest"]

        roles = list(cfg["blue"]) + list(cfg["red"])
        self.rng.shuffle(roles)
        for player, role in zip(self.players, roles):
            self.player_roles[player.id] = role
            self.player_sides[player.id] = "blue" if role in BLUE_ROLES else "red"

        self.leader_idx = self.rng.randrange(len(self.players))
        self.phase = "team_building"
        self._set_pending("nominate_team", [self.players[self.leader_idx].id])

        return EngineResult(
            events=[
                self._event(
                    "game_started",
                    {
                        "game": "avalon",
                        "players": [p.id for p in self.players],
                        "leader": self._leader_id(),
                        "quest_sizes": list(self.quest_sizes),
                    },
                )
            ],
            pending=self.pending(),
        )

    def pending(self) -> PendingState:
        waiting = [p for p in self._pending_players if p not in self._pending_decisions]
        return PendingState(
            request_id=self._request_id,
            action=self._pending_action,
            waiting_for=waiting,
            collected=list(self._pending_decisions),
            parallel=len(waiting) > 1,
        )

    def view_for(self, player_id: str, request_id: str | None = None) -> PlayerView:
        self._require_player(player_id)
        if request_id is not None and request_id != self._request_id:
            raise ValueError("request_id is not current")
        action = self._pending_action if player_id in self._pending_players else None
        rid = self._request_id if action else request_id
        return PlayerView(
            session_id=self.session_id,
            player_id=player_id,
            request_id=rid,
            action=action,
            public=self.public_state(),
            private=self._private_state(player_id),
            legal_actions=self.legal_actions(player_id, self._request_id) if action else [],
            message=self._message_for(player_id),
        )

    def legal_actions(self, player_id: str, request_id: str) -> list[dict[str, Any]]:
        self._require_player(player_id)
        if request_id != self._request_id or player_id not in self._pending_players:
            return []
        if player_id in self._pending_decisions:
            return []

        action = self._pending_action
        if action == "nominate_team":
            return [{"action": "nominate_team", "size": self.quest_sizes[self.round - 1], "players": self._player_ids()}]
        if action == "discuss":
            return [{"action": "speak"}, {"action": "pass"}]
        if action == "vote_team":
            return [{"action": "approve"}, {"action": "reject"}]
        if action == "quest_card":
            if self.player_sides[player_id] == "blue":
                return [{"action": "success"}]
            return [{"action": "success"}, {"action": "fail"}]
        if action == "assassinate":
            return [
                {"action": "assassinate", "target": target}
                for target in self._player_ids()
                if self.player_sides[target] == "blue"
            ]
        return []

    def submit(self, player_id: str, request_id: str, decision: dict, message: str = "") -> EngineResult:
        self._require_player(player_id)
        if request_id != self._request_id:
            raise ValueError("request_id is not current")
        if player_id not in self._pending_players:
            raise ValueError(f"{player_id} is not waiting for action")
        if player_id in self._pending_decisions:
            raise ValueError(f"{player_id} already submitted")

        self._validate(player_id, decision)
        payload = dict(decision)
        if message:
            payload["message"] = message
            self.chat_log.append(
                {"round": self.round, "phase": self.phase, "player": player_id, "message": message}
            )

        self._pending_decisions[player_id] = payload
        events = [self._event("decision_submitted", {"player": player_id, "action": self._pending_action})]
        if len(self._pending_decisions) < len(self._pending_players):
            return EngineResult(events=events, pending=self.pending())

        advanced = self._advance()
        return EngineResult(events=events + advanced.events, pending=advanced.pending, game_over=advanced.game_over)

    def public_state(self) -> dict[str, Any]:
        return {
            "game": "avalon",
            "theme": self.config.get("theme", ""),
            "setting": self.config.get("setting", ""),
            "phase": self.phase,
            "round": self.round,
            "attempt": self.attempt,
            "score": dict(self.score),
            "quest_sizes": list(self.quest_sizes),
            "protected_quest": self.protected_quest,
            "reject_count": self.reject_count,
            "max_rejects": 5,
            "current_team": list(self.current_team),
            "leader": self._leader_id() if self.players else None,
            "players": [public_player_profile(player) for player in self.players],
            "quest_history": copy.deepcopy(self.quest_history),
            "vote_history": copy.deepcopy(self.vote_history),
            "chat_log": copy.deepcopy(self.chat_log),
        }

    def snapshot(self) -> dict[str, Any]:
        return {
            "seed": self.seed,
            "session_id": self.session_id,
            "players": [p.__dict__ for p in self.players],
            "config": copy.deepcopy(self.config),
            "player_roles": dict(self.player_roles),
            "player_sides": dict(self.player_sides),
            "quest_sizes": list(self.quest_sizes),
            "protected_quest": self.protected_quest,
            "phase": self.phase,
            "round": self.round,
            "attempt": self.attempt,
            "leader_idx": self.leader_idx,
            "reject_count": self.reject_count,
            "current_team": list(self.current_team),
            "score": dict(self.score),
            "quest_history": copy.deepcopy(self.quest_history),
            "vote_history": copy.deepcopy(self.vote_history),
            "chat_log": copy.deepcopy(self.chat_log),
            "pending_action": self._pending_action,
            "pending_players": list(self._pending_players),
            "pending_decisions": copy.deepcopy(self._pending_decisions),
            "request_id": self._request_id,
            "event_seq": self._event_seq,
        }

    @classmethod
    def restore(cls, snapshot: dict[str, Any]) -> "AvalonGame":
        game = cls(seed=snapshot.get("seed"))
        game.session_id = snapshot.get("session_id", "")
        game.players = [PlayerConfig(**data) for data in snapshot["players"]]
        game.config = copy.deepcopy(snapshot.get("config", {}))
        game.player_roles = dict(snapshot["player_roles"])
        game.player_sides = dict(snapshot["player_sides"])
        game.quest_sizes = list(snapshot["quest_sizes"])
        game.protected_quest = snapshot.get("protected_quest")
        game.phase = snapshot["phase"]
        game.round = int(snapshot["round"])
        game.attempt = int(snapshot["attempt"])
        game.leader_idx = int(snapshot["leader_idx"])
        game.reject_count = int(snapshot["reject_count"])
        game.current_team = list(snapshot["current_team"])
        game.score = dict(snapshot["score"])
        game.quest_history = copy.deepcopy(snapshot.get("quest_history", []))
        game.vote_history = copy.deepcopy(snapshot.get("vote_history", []))
        game.chat_log = copy.deepcopy(snapshot.get("chat_log", []))
        game._pending_action = snapshot.get("pending_action", "")
        game._pending_players = list(snapshot.get("pending_players", []))
        game._pending_decisions = copy.deepcopy(snapshot.get("pending_decisions", {}))
        game._request_id = snapshot.get("request_id", "")
        game._event_seq = int(snapshot.get("event_seq", 0))
        return game

    def _advance(self) -> EngineResult:
        action = self._pending_action
        decisions = copy.deepcopy(self._pending_decisions)
        pending_players = list(self._pending_players)
        self._pending_decisions = {}

        if action == "nominate_team":
            return self._process_nomination(decisions)
        if action == "discuss":
            return self._process_discussion()
        if action == "vote_team":
            return self._process_votes(decisions)
        if action == "quest_card":
            return self._process_quest(decisions)
        if action == "assassinate":
            return self._process_assassination(decisions, pending_players)
        raise ValueError(f"unknown pending action: {action}")

    def _process_nomination(self, decisions: dict[str, dict[str, Any]]) -> EngineResult:
        leader = self._leader_id()
        self.current_team = list(decisions[leader]["team"])
        self.phase = "discussion"
        self._set_pending("discuss", self._player_ids())
        return EngineResult(
            events=[
                self._event(
                    "team_nominated",
                    {
                        "round": self.round,
                        "attempt": self.attempt,
                        "leader": leader,
                        "team": list(self.current_team),
                    },
                )
            ],
            pending=self.pending(),
        )

    def _process_discussion(self) -> EngineResult:
        self.phase = "voting"
        self._set_pending("vote_team", self._player_ids())
        return EngineResult(events=[self._event("discussion_finished", {"round": self.round})], pending=self.pending())

    def _process_votes(self, decisions: dict[str, dict[str, Any]]) -> EngineResult:
        votes = {player_id: decisions[player_id]["action"] for player_id in self._player_ids()}
        approves = sum(1 for value in votes.values() if value == "approve")
        rejects = len(votes) - approves
        self.vote_history.append(
            {
                "round": self.round,
                "attempt": self.attempt,
                "team": list(self.current_team),
                "votes": dict(votes),
                "approve_count": approves,
                "reject_count": rejects,
            }
        )

        events = [
            self._event(
                "team_vote_resolved",
                {
                    "round": self.round,
                    "attempt": self.attempt,
                    "team": list(self.current_team),
                    "votes": dict(votes),
                    "approve_count": approves,
                    "reject_count": rejects,
                },
            )
        ]

        if approves > rejects:
            self.phase = "quest"
            self.attempt = 1
            self.reject_count = 0
            self._set_pending("quest_card", list(self.current_team))
            return EngineResult(events=events, pending=self.pending())

        self.reject_count += 1
        self.attempt += 1
        if self.reject_count >= 5:
            self.phase = "game_over"
            return EngineResult(events=events, game_over=self._final_result("red", "five rejected teams"))

        self.leader_idx = (self.leader_idx + 1) % len(self.players)
        self.phase = "team_building"
        self._set_pending("nominate_team", [self._leader_id()])
        return EngineResult(events=events, pending=self.pending())

    def _process_quest(self, decisions: dict[str, dict[str, Any]]) -> EngineResult:
        fails = sum(1 for player_id in self.current_team if decisions[player_id]["action"] == "fail")
        fail_threshold = 2 if self.protected_quest == self.round else 1
        success = fails < fail_threshold

        if success:
            self.score["blue"] += 1
        else:
            self.score["red"] += 1

        record = {"round": self.round, "team": list(self.current_team), "success": success, "fail_count": fails}
        self.quest_history.append(record)
        events = [self._event("quest_resolved", {"score": dict(self.score), **record})]

        if self.score["red"] >= 3:
            self.phase = "game_over"
            return EngineResult(events=events, game_over=self._final_result("red", "three failed quests"))

        if self.score["blue"] >= 3:
            assassin = self._assassin_id()
            self.phase = "assassination"
            self._set_pending("assassinate", [assassin])
            return EngineResult(events=events, pending=self.pending())

        self.round += 1
        self.leader_idx = (self.leader_idx + 1) % len(self.players)
        self.current_team = []
        self.phase = "team_building"
        self._set_pending("nominate_team", [self._leader_id()])
        return EngineResult(events=events, pending=self.pending())

    def _process_assassination(
        self, decisions: dict[str, dict[str, Any]], pending_players: list[str]
    ) -> EngineResult:
        assassin = pending_players[0]
        target = decisions[assassin]["target"]
        self.phase = "game_over"
        winner = "red" if self.player_roles[target] == "merlin" else "blue"
        reason = "assassin found merlin" if winner == "red" else "assassin missed merlin"
        return EngineResult(
            events=[self._event("assassination_resolved", {"assassin": assassin, "target": target, "winner": winner})],
            game_over=self._final_result(winner, reason, {"assassin": assassin, "target": target}),
        )

    def _validate(self, player_id: str, decision: dict[str, Any]) -> None:
        action = decision.get("action")
        expected = self._pending_action
        if expected == "nominate_team":
            if action != "nominate_team":
                raise ValueError("expected nominate_team")
            team = list(decision.get("team", []))
            size = self.quest_sizes[self.round - 1]
            if len(team) != size:
                raise ValueError(f"team must contain {size} players")
            if len(set(team)) != len(team):
                raise ValueError("team cannot contain duplicate players")
            unknown = [member for member in team if member not in self._player_ids()]
            if unknown:
                raise ValueError(f"unknown team member: {unknown[0]}")
            return

        if expected == "discuss":
            if action not in {"speak", "pass"}:
                raise ValueError("expected speak or pass")
            return

        if expected == "vote_team":
            if action not in {"approve", "reject"}:
                raise ValueError("expected approve or reject")
            return

        if expected == "quest_card":
            if action not in {"success", "fail"}:
                raise ValueError("expected success or fail")
            if self.player_sides[player_id] == "blue" and action == "fail":
                raise ValueError("blue players must play success")
            return

        if expected == "assassinate":
            if action != "assassinate":
                raise ValueError("expected assassinate")
            target = decision.get("target")
            if target not in self._player_ids():
                raise ValueError("unknown target")
            if self.player_sides[target] != "blue":
                raise ValueError("assassin must target a blue player")
            return

        raise ValueError(f"unknown pending action: {expected}")

    def _private_state(self, player_id: str) -> dict[str, Any]:
        role = self.player_roles[player_id]
        return {
            "role_key": role,
            "role": ROLE_NAMES[role],
            "side": self.player_sides[player_id],
            "knowledge": self._night_knowledge(player_id),
        }

    def _night_knowledge(self, player_id: str) -> dict[str, Any]:
        role = self.player_roles[player_id]
        if role == "merlin":
            return {
                "red_players": [
                    pid for pid, other_role in self.player_roles.items() if other_role in RED_ROLES and other_role != "mordred"
                ],
                "note": "Mordred, if present, is hidden from Merlin.",
            }
        if role == "percival":
            return {
                "merlin_or_morgana": [
                    pid for pid, other_role in self.player_roles.items() if other_role in {"merlin", "morgana"}
                ],
                "note": "One is Merlin and one is Morgana.",
            }
        if role in {"morgana", "assassin", "mordred", "minion"}:
            visible_red = [
                pid
                for pid, other_role in self.player_roles.items()
                if pid != player_id and other_role in RED_ROLES and other_role != "oberon"
            ]
            knowledge: dict[str, Any] = {"fellow_red": visible_red}
            if "oberon" in self.player_roles.values():
                knowledge["note"] = "Oberon is red but hidden from other red players."
            return knowledge
        if role == "oberon":
            return {"note": "You are red, but you do not know the other red players."}
        return {"note": "No special night knowledge."}

    def _message_for(self, player_id: str) -> str:
        if player_id not in self._pending_players:
            return ""
        if self._pending_action == "nominate_team":
            return f"Nominate {self.quest_sizes[self.round - 1]} players for the quest."
        if self._pending_action == "discuss":
            return "Discuss the nominated team."
        if self._pending_action == "vote_team":
            return f"Vote on team {', '.join(self._player_name(player_id) for player_id in self.current_team)}."
        if self._pending_action == "quest_card":
            return "Choose a quest card."
        if self._pending_action == "assassinate":
            return "Choose a blue player as Merlin."
        return ""

    def _set_pending(self, action: str, players: list[str]) -> None:
        self._pending_action = action
        self._pending_players = list(players)
        self._pending_decisions = {}
        self._request_id = new_request_id()

    def _event(self, event_type: str, data: dict[str, Any]) -> Event:
        self._event_seq += 1
        return Event(seq=self._event_seq, type=event_type, data=data)

    def _final_result(self, winner: str, reason: str, extra: dict[str, Any] | None = None) -> dict[str, Any]:
        result = {
            "winner": winner,
            "reason": reason,
            "score": dict(self.score),
            "roles": {pid: ROLE_NAMES[role] for pid, role in self.player_roles.items()},
            "role_keys": dict(self.player_roles),
            "quest_history": copy.deepcopy(self.quest_history),
            "vote_history": copy.deepcopy(self.vote_history),
            "chat_log": copy.deepcopy(self.chat_log),
        }
        if extra:
            result.update(extra)
        return result

    def _assassin_id(self) -> str:
        for player_id, role in self.player_roles.items():
            if role == "assassin":
                return player_id
        raise ValueError("assassin role is missing")

    def _leader_id(self) -> str:
        return self.players[self.leader_idx].id

    def _player_ids(self) -> list[str]:
        return [player.id for player in self.players]

    def _player_name(self, player_id: str) -> str:
        for player in self.players:
            if player.id == player_id:
                return player.name
        return player_id

    def _require_player(self, player_id: str) -> None:
        if player_id not in self._player_ids():
            raise ValueError(f"unknown player: {player_id}")
