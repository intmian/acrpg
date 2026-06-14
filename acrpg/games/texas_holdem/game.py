from __future__ import annotations

import copy
from itertools import combinations
import random
from typing import Any

from acrpg.core.ids import new_request_id
from acrpg.core.types import EngineResult, Event, PendingState, PlayerConfig, PlayerView, public_player_profile


RANKS = "23456789TJQKA"
SUITS = "shdc"
RANK_VALUE = {rank: index + 2 for index, rank in enumerate(RANKS)}
CATEGORY_NAMES = {
    8: "straight_flush",
    7: "four_kind",
    6: "full_house",
    5: "flush",
    4: "straight",
    3: "three_kind",
    2: "two_pair",
    1: "one_pair",
    0: "high_card",
}


class TexasHoldemGame:
    def __init__(self, seed: int | None = None):
        self.seed = seed
        self.rng = random.Random(seed)
        self.session_id = ""
        self.players: list[PlayerConfig] = []
        self.config: dict[str, Any] = {}
        self.hole_cards: dict[str, list[str]] = {}
        self.community: list[str] = []
        self.folded: set[str] = set()
        self.phase = "setup"
        self._pending_action = ""
        self._pending_players: list[str] = []
        self._pending_decisions: dict[str, dict[str, Any]] = {}
        self._request_id = ""
        self._event_seq = 0

    def start(self, players: list[PlayerConfig], config: dict, seed: int | None = None) -> EngineResult:
        if seed is not None:
            self.seed = seed
            self.rng = random.Random(seed)
        if len(players) < 2 or len(players) > 10:
            raise ValueError(f"texas_holdem supports 2-10 players, got {len(players)}")

        self.players = list(players)
        self.config = dict(config)
        deck = [rank + suit for rank in RANKS for suit in SUITS]
        self.rng.shuffle(deck)
        self.hole_cards = {player.id: [deck.pop(), deck.pop()] for player in self.players}
        self.community = [deck.pop() for _ in range(5)]
        self.folded = set()
        self.phase = "decision"
        self._set_pending("texas_action", self._player_ids())
        return EngineResult(
            events=[
                self._event(
                    "hand_started",
                    {"game": "texas_holdem", "players": self._player_ids(), "community_count": 5},
                )
            ],
            pending=self.pending(),
        )

    def pending(self) -> PendingState:
        waiting = [player for player in self._pending_players if player not in self._pending_decisions]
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
        return PlayerView(
            session_id=self.session_id,
            player_id=player_id,
            request_id=self._request_id if action else request_id,
            action=action,
            public=self.public_state(),
            private={
                "role_key": "player",
                "role": "玩家",
                "side": "solo",
                "hole_cards": list(self.hole_cards[player_id]),
                "knowledge": {"note": "Only your hole cards are private."},
            },
            legal_actions=self.legal_actions(player_id, self._request_id) if action else [],
            message="Choose whether to stay in for showdown or fold.",
        )

    def legal_actions(self, player_id: str, request_id: str) -> list[dict[str, Any]]:
        self._require_player(player_id)
        if request_id != self._request_id or player_id not in self._pending_players:
            return []
        if player_id in self._pending_decisions:
            return []
        return [{"action": "check"}, {"action": "fold"}]

    def submit(self, player_id: str, request_id: str, decision: dict, message: str = "") -> EngineResult:
        self._require_player(player_id)
        if request_id != self._request_id:
            raise ValueError("request_id is not current")
        if player_id not in self._pending_players:
            raise ValueError(f"{player_id} is not waiting for action")
        if player_id in self._pending_decisions:
            raise ValueError(f"{player_id} already submitted")
        if decision.get("action") not in {"check", "fold"}:
            raise ValueError("expected check or fold")

        self._pending_decisions[player_id] = dict(decision)
        events = [self._event("decision_submitted", {"player": player_id, "action": "texas_action"})]
        if len(self._pending_decisions) < len(self._pending_players):
            return EngineResult(events=events, pending=self.pending())
        advanced = self._showdown()
        return EngineResult(events=events + advanced.events, game_over=advanced.game_over)

    def public_state(self) -> dict[str, Any]:
        return {
            "game": "texas_holdem",
            "theme": self.config.get("theme", ""),
            "setting": self.config.get("setting", ""),
            "phase": self.phase,
            "players": [public_player_profile(player) for player in self.players],
            "community": list(self.community if self.phase == "game_over" else []),
            "folded": sorted(self.folded),
            "pot": len(self.players) * 10,
        }

    def snapshot(self) -> dict[str, Any]:
        return {
            "seed": self.seed,
            "session_id": self.session_id,
            "players": [player.__dict__ for player in self.players],
            "config": copy.deepcopy(self.config),
            "hole_cards": copy.deepcopy(self.hole_cards),
            "community": list(self.community),
            "folded": sorted(self.folded),
            "phase": self.phase,
            "pending_action": self._pending_action,
            "pending_players": list(self._pending_players),
            "pending_decisions": copy.deepcopy(self._pending_decisions),
            "request_id": self._request_id,
            "event_seq": self._event_seq,
        }

    @classmethod
    def restore(cls, snapshot: dict[str, Any]) -> "TexasHoldemGame":
        game = cls(seed=snapshot.get("seed"))
        game.session_id = snapshot.get("session_id", "")
        game.players = [PlayerConfig(**data) for data in snapshot["players"]]
        game.config = copy.deepcopy(snapshot.get("config", {}))
        game.hole_cards = copy.deepcopy(snapshot["hole_cards"])
        game.community = list(snapshot["community"])
        game.folded = set(snapshot.get("folded", []))
        game.phase = snapshot["phase"]
        game._pending_action = snapshot.get("pending_action", "")
        game._pending_players = list(snapshot.get("pending_players", []))
        game._pending_decisions = copy.deepcopy(snapshot.get("pending_decisions", {}))
        game._request_id = snapshot.get("request_id", "")
        game._event_seq = int(snapshot.get("event_seq", 0))
        return game

    def _showdown(self) -> EngineResult:
        for player_id, decision in self._pending_decisions.items():
            if decision["action"] == "fold":
                self.folded.add(player_id)
        active = [player.id for player in self.players if player.id not in self.folded]
        if not active:
            active = [self.players[0].id]

        hand_scores = {
            player_id: best_hand(self.hole_cards[player_id] + self.community)
            for player_id in active
        }
        winner = max(active, key=lambda player_id: hand_scores[player_id]["score"])
        self.phase = "game_over"
        result = {
            "winner": winner,
            "reason": "showdown winner",
            "community": list(self.community),
            "hands": {player_id: list(cards) for player_id, cards in self.hole_cards.items()},
            "folded": sorted(self.folded),
            "hand_ranks": {
                player_id: {
                    "category": data["category"],
                    "best_five": data["best_five"],
                }
                for player_id, data in hand_scores.items()
            },
        }
        return EngineResult(
            events=[self._event("showdown_resolved", {"winner": winner, "community": list(self.community)})],
            game_over=result,
        )

    def _set_pending(self, action: str, players: list[str]) -> None:
        self._pending_action = action
        self._pending_players = list(players)
        self._pending_decisions = {}
        self._request_id = new_request_id()

    def _event(self, event_type: str, data: dict[str, Any]) -> Event:
        self._event_seq += 1
        return Event(seq=self._event_seq, type=event_type, data=data)

    def _player_ids(self) -> list[str]:
        return [player.id for player in self.players]

    def _require_player(self, player_id: str) -> None:
        if player_id not in self._player_ids():
            raise ValueError(f"unknown player: {player_id}")


def best_hand(cards: list[str]) -> dict[str, Any]:
    best: tuple[int, list[int]] | None = None
    best_five: list[str] = []
    for combo in combinations(cards, 5):
        score = score_five(list(combo))
        if best is None or score > best:
            best = score
            best_five = list(combo)
    assert best is not None
    return {"score": best, "category": CATEGORY_NAMES[best[0]], "best_five": best_five}


def score_five(cards: list[str]) -> tuple[int, list[int]]:
    values = sorted((RANK_VALUE[card[0]] for card in cards), reverse=True)
    suits = [card[1] for card in cards]
    counts: dict[int, int] = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    groups = sorted(((count, value) for value, count in counts.items()), reverse=True)
    flush = len(set(suits)) == 1
    straight_high = _straight_high(values)

    if flush and straight_high:
        return (8, [straight_high])
    if groups[0][0] == 4:
        four = groups[0][1]
        kicker = max(value for value in values if value != four)
        return (7, [four, kicker])
    if groups[0][0] == 3 and groups[1][0] == 2:
        return (6, [groups[0][1], groups[1][1]])
    if flush:
        return (5, values)
    if straight_high:
        return (4, [straight_high])
    if groups[0][0] == 3:
        three = groups[0][1]
        kickers = [value for value in values if value != three]
        return (3, [three] + kickers)
    if groups[0][0] == 2 and groups[1][0] == 2:
        pairs = sorted([groups[0][1], groups[1][1]], reverse=True)
        kicker = max(value for value in values if value not in pairs)
        return (2, pairs + [kicker])
    if groups[0][0] == 2:
        pair = groups[0][1]
        kickers = [value for value in values if value != pair]
        return (1, [pair] + kickers)
    return (0, values)


def _straight_high(values: list[int]) -> int | None:
    unique = sorted(set(values), reverse=True)
    if unique == [14, 5, 4, 3, 2]:
        return 5
    if len(unique) != 5:
        return None
    if unique[0] - unique[-1] == 4:
        return unique[0]
    return None
