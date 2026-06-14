from __future__ import annotations

from acrpg.server.gateway import PlayerGateway


class MockWorker:
    def __init__(self, player_id: str):
        self.player_id = player_id

    def decide(self, gateway: PlayerGateway, token: str, request_id: str) -> dict:
        view = gateway.view(token, request_id)
        role = view.private["role"]
        side = view.private["side"]
        action = view.action
        if action == "nominate_team":
            spec = view.legal_actions[0]
            team = list(spec["players"])[: int(spec["size"])]
            return {
                "decision": {"action": "nominate_team", "team": team},
                "message": f"Nominate {', '.join(team)}.",
                "thoughts": f"I am {role} on {side}; I will nominate the first legal team to keep the simulation deterministic.",
            }
        if action == "discuss":
            return {
                "decision": {"action": "pass"},
                "message": "No comment.",
                "thoughts": f"I am {role}; I will avoid revealing private information during discussion.",
            }
        if action == "vote_team":
            return {
                "decision": {"action": "approve"},
                "message": "Approve.",
                "thoughts": f"I am {role}; I will approve so the smoke game advances predictably.",
            }
        if action == "quest_card":
            choices = {item["action"] for item in view.legal_actions}
            choice = "fail" if "fail" in choices else "success"
            return {
                "decision": {"action": choice},
                "message": "",
                "thoughts": f"I am {role}; legal quest choices are {sorted(choices)}, so I choose {choice}.",
            }
        if action == "assassinate":
            target = view.legal_actions[0]["target"]
            return {
                "decision": {"action": "assassinate", "target": target},
                "message": f"Target {target}.",
                "thoughts": f"I am {role}; I will target the first legal blue candidate, {target}.",
            }
        if action == "texas_action":
            cards = ", ".join(view.private.get("hole_cards", []))
            return {
                "decision": {"action": "check"},
                "message": "Check.",
                "thoughts": f"My hole cards are {cards}; I will stay in for the deterministic showdown.",
            }
        raise RuntimeError(f"mock worker cannot decide for action: {action}")
