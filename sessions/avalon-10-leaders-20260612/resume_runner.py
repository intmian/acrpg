import copy
import random
import time
from pathlib import Path

from acrpg.registry import load_game
from acrpg.runner import validate_bot_response
from acrpg.session import read_json, read_jsonl, write_json, append_jsonl
from acrpg.subagents import FileSubagentBackend
from acrpg.names import safe_name


SESSION = Path("sessions/avalon-10-leaders-20260612")
GAME = "avalon"
SEED = 20260612


def normalize(runner, response):
    while response and response.get("type") == "transition":
        if response.get("broadcast"):
            runner.event("broadcast", response["broadcast"])
        response = response.get("next")
    if response and response.get("type") in ("init_result", "hand_start"):
        if response.get("human_infos"):
            runner.event("human_infos", response["human_infos"])
        if response.get("broadcast"):
            runner.event("broadcast", response["broadcast"])
        response = response.get("next")
    return response


class ResumeRunner:
    def __init__(self):
        self.players = read_json(SESSION / "players.json")
        self.config = read_json(SESSION / "config.json")
        self.events = read_jsonl(SESSION / "events.jsonl")
        self.event_seq = max((e["seq"] for e in self.events), default=0)
        self.decision_count = len([e for e in self.events if e["type"] == "decision"])
        self.observation_count = len([e for e in self.events if e["type"] == "observation"])
        self.backend = FileSubagentBackend(SESSION, timeout=3600, poll_interval=1)
        self.backend.request_seq = len(list((SESSION / "subagent_requests").glob("*.json")))

    def event(self, event_type, data):
        self.event_seq += 1
        append_jsonl(SESSION / "events.jsonl", {
            "seq": self.event_seq,
            "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "type": event_type,
            "data": data,
        })

    def record_observation(self, obs):
        self.observation_count += 1
        name = f"{self.observation_count:04d}_{safe_name(obs['player'], fallback_prefix='player')}.json"
        rel = Path("observations") / name
        write_json(SESSION / rel, obs)
        self.event("observation", {
            "player": obs["player"],
            "action": obs["action"],
            "path": str(rel).replace("\\", "/"),
        })

    def record_decision(self, player, action, bot_response):
        self.decision_count += 1
        name = f"{self.decision_count:04d}_{safe_name(player, fallback_prefix='player')}.json"
        rel = Path("decisions") / name
        payload = {"player": player, "action": action, **bot_response}
        write_json(SESSION / rel, payload)
        self.event("decision", {
            "player": player,
            "action": action,
            "decision": bot_response["decision"],
            "message": bot_response["message"],
            "path": str(rel).replace("\\", "/"),
        })

    def replay_game_to_current(self):
        random.seed(SEED)
        game = load_game(GAME)()
        response = game.init(self.players, self.config)
        response = self.normalize_without_events(response)
        for event in self.events:
            if event["type"] != "decision":
                continue
            data = event["data"]
            decision = copy.deepcopy(data["decision"])
            decision["message"] = data.get("message", "")
            response = self.normalize_without_events(game.handle(data["player"], decision))
        return game, response

    def normalize_without_events(self, response):
        while response and response.get("type") == "transition":
            response = response.get("next")
        if response and response.get("type") in ("init_result", "hand_start"):
            response = response.get("next")
        return response

    def decide_and_submit(self, game, obs, existing_request=None):
        if existing_request is not None:
            bot_response = validate_bot_response(read_json(Path(existing_request["response_path"])))
        else:
            bot_response = validate_bot_response(self.backend.decide(GAME, obs))
        self.record_decision(obs["player"], obs["action"], bot_response)
        decision = copy.deepcopy(bot_response["decision"])
        decision["message"] = bot_response["message"]
        return normalize(self, game.handle(obs["player"], decision))

    def run(self):
        game, response = self.replay_game_to_current()

        existing_request_path = SESSION / "subagent_requests" / "0085_player_174424f6.json"
        request = read_json(existing_request_path)
        obs = request["observation"]
        response = self.decide_and_submit(game, obs, existing_request=request)

        while response is not None:
            rtype = response.get("type")
            if rtype == "game_over":
                self.event("game_over", response)
                summary = {
                    "session_dir": str(SESSION),
                    "game": GAME,
                    "players": self.players,
                    "winner": response.get("winner"),
                    "result": response.get("result", {}),
                    "score": response.get("result", {}).get("score"),
                    "roles": response.get("result", {}).get("roles"),
                    "quest_history": response.get("result", {}).get("quest_history"),
                    "vote_rounds": len(response.get("result", {}).get("vote_history", [])),
                    "decision_count": self.decision_count,
                    "observation_count": self.observation_count,
                }
                write_json(SESSION / "game_summary.json", summary)
                write_json(SESSION / "replay.json", {"summary": summary, "events": read_jsonl(SESSION / "events.jsonl")})
                write_json(SESSION / "status.json", {"status": "finished", "game": GAME, "players": self.players, "summary": summary})
                return

            if rtype == "broadcast":
                self.event("broadcast", response)
                pending = game.query("pending_status").get("data", {})
                requests = [game.query("observe", player=p) for p in pending.get("waiting_for", [])]
            elif rtype == "action_request":
                requests = [response]
            elif rtype == "action_requests":
                requests = list(response.get("requests", []))
            else:
                raise RuntimeError(f"unexpected response: {response}")

            submit_responses = []
            for req in requests:
                obs = game.query("observe", player=req["player"])
                self.record_observation(obs)
                submit_responses.append(self.decide_and_submit(game, obs))
            response = submit_responses[-1]


if __name__ == "__main__":
    ResumeRunner().run()
