"""Deterministic built-in AI backend for runner and smoke tests."""

from __future__ import annotations


class MockAIBackend:
    """Small deterministic backend that returns valid decisions from observations."""

    def decide(self, game_name: str, observation: dict, retry: str | None = None) -> dict:
        if game_name == "avalon":
            return self._decide_avalon(observation)
        return self._decide_first_legal(observation)

    def _decide_avalon(self, obs: dict) -> dict:
        player = obs["player"]
        action = obs["action"]
        public = obs.get("public", {})
        private = obs.get("private", {})
        legal = obs.get("legal", [])
        side = private.get("side")
        knowledge = private.get("knowledge", {})

        if action == "nominate_team":
            spec = legal[0]
            size = spec["size"]
            all_players = list(spec["players"])
            red_seen = set(knowledge.get("red_players", []))
            fellow_red = set(knowledge.get("fellow_red", []))
            team = [player]
            pool = [p for p in all_players if p not in team]
            if side == "blue":
                pool = [p for p in pool if p not in red_seen] + [p for p in pool if p in red_seen]
            elif side == "red":
                pool = [p for p in pool if p not in fellow_red] + [p for p in pool if p in fellow_red]
            for candidate in pool:
                if len(team) < size:
                    team.append(candidate)
            return {
                "decision": {"action": "nominate_team", "team": team[:size]},
                "message": f"我提名 {', '.join(team[:size])}。",
            }

        if action == "discuss":
            team = public.get("current_team") or []
            return {
                "decision": {"action": "speak"},
                "message": f"我会观察 {team} 的投票理由和任务反馈。",
            }

        if action == "vote_team":
            team = public.get("current_team") or []
            red_seen = set(knowledge.get("red_players", []))
            fellow_red = set(knowledge.get("fellow_red", []))
            vote = "approve"
            if side == "blue" and any(p in red_seen for p in team):
                vote = "reject"
            elif side == "red" and any(p in fellow_red or p == player for p in team):
                vote = "approve"
            return {"decision": {"action": vote}, "message": f"我投 {vote}。"}

        if action == "quest_card":
            card = "fail" if side == "red" else "success"
            return {"decision": {"action": card}, "message": ""}

        if action == "assassinate":
            target = legal[0]["target"]
            return {
                "decision": {"action": "assassinate", "target": target},
                "message": f"我选择刺杀 {target}。",
            }

        return self._decide_first_legal(obs)

    def _decide_first_legal(self, obs: dict) -> dict:
        legal = obs.get("legal", [])
        if not legal:
            return {"decision": {"action": "pass"}, "message": ""}
        first = dict(legal[0])
        action = first.pop("action", "pass")
        decision = {"action": action}
        if action == "call" and "amount" in first:
            decision["amount"] = first["amount"]
        return {"decision": decision, "message": ""}
