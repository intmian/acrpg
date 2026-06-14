from __future__ import annotations

from acrpg.server.gateway import PlayerGateway


class MockWorker:
    def __init__(self, player_id: str):
        self.player_id = player_id

    def decide(self, gateway: PlayerGateway, token: str, request_id: str) -> dict:
        view = gateway.view(token, request_id)
        action = view.action
        if action == "nominate_team":
            spec = view.legal_actions[0]
            team = list(spec["players"])[: int(spec["size"])]
            return {"decision": {"action": "nominate_team", "team": team}, "message": f"Nominate {', '.join(team)}."}
        if action == "discuss":
            return {"decision": {"action": "pass"}, "message": "No comment."}
        if action == "vote_team":
            return {"decision": {"action": "approve"}, "message": "Approve."}
        if action == "quest_card":
            choices = {item["action"] for item in view.legal_actions}
            choice = "fail" if "fail" in choices else "success"
            return {"decision": {"action": choice}, "message": ""}
        if action == "assassinate":
            target = view.legal_actions[0]["target"]
            return {"decision": {"action": "assassinate", "target": target}, "message": f"Target {target}."}
        raise RuntimeError(f"mock worker cannot decide for action: {action}")

