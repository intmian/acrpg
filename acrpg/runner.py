"""Admin-side game runners for ACRPG."""

from __future__ import annotations

import copy
import random
import time
from pathlib import Path
from typing import Any

from acrpg.mock_ai import MockAIBackend
from acrpg.names import safe_name
from acrpg.registry import load_game
from acrpg.session import append_jsonl, create_session_config, read_jsonl, write_json


def validate_bot_response(response: Any) -> dict:
    if not isinstance(response, dict):
        raise ValueError("bot response must be an object")
    decision = response.get("decision")
    if not isinstance(decision, dict):
        raise ValueError("bot response must contain object field 'decision'")
    message = response.get("message", "")
    if message is None:
        message = ""
    if not isinstance(message, str):
        raise ValueError("bot response field 'message' must be a string")
    return {"decision": decision, "message": message}


class PureAIRunner:
    def __init__(
        self,
        game_name: str,
        players: list[str],
        config: dict | None,
        session_dir: Path,
        seed: int | None = None,
        backend: Any | None = None,
        max_steps: int = 500,
        max_retries: int = 2,
    ):
        self.game_name = game_name
        self.players = list(players)
        self.config = dict(config or {})
        self.session_dir = Path(session_dir)
        self.seed = seed
        self.backend = backend or MockAIBackend()
        self.max_steps = max_steps
        self.max_retries = max_retries
        self.event_seq = 0
        self.decision_count = 0
        self.observation_count = 0

    def run(self) -> dict:
        if self.seed is not None:
            random.seed(self.seed)

        create_session_config(self.session_dir, self.players, self.config)
        self._write_status("running")
        self._event("session_start", {
            "game": self.game_name,
            "players": self.players,
            "seed": self.seed,
        })
        self._initialize_backend()

        game_class = load_game(self.game_name)
        game = game_class()
        response = game.init(self.players, self.config)
        response = self._normalize_response(response)

        steps = 0
        result = None
        while response is not None:
            steps += 1
            if steps > self.max_steps:
                raise RuntimeError(f"runner exceeded max_steps={self.max_steps}")

            rtype = response.get("type")
            if rtype == "game_over":
                result = response
                self._event("game_over", response)
                break

            if rtype == "action_request":
                requests = [response]
            elif rtype == "action_requests":
                requests = list(response.get("requests", []))
            elif rtype == "broadcast":
                self._event("broadcast", response)
                pending = game.query("pending_status").get("data", {})
                requests = [game.query("observe", player=p) for p in pending.get("waiting_for", [])]
            else:
                raise RuntimeError(f"unexpected engine response: {response}")

            submit_responses = []
            for req in requests:
                obs = game.query("observe", player=req["player"])
                if obs.get("type") == "error":
                    raise RuntimeError(obs.get("message", "observation failed"))
                self._record_observation(obs)
                submit_responses.append(self._decide_and_submit(game, obs))

            response = submit_responses[-1]

        if result is None:
            raise RuntimeError("game finished without game_over result")

        summary = self._build_summary(result, steps)
        write_json(self.session_dir / "game_summary.json", summary)
        replay = {"summary": summary, "events": read_jsonl(self.session_dir / "events.jsonl")}
        write_json(self.session_dir / "replay.json", replay)
        self._write_status("finished", summary)
        return summary

    def _normalize_response(self, response: dict | None) -> dict | None:
        while response and response.get("type") == "transition":
            if response.get("broadcast"):
                self._event("broadcast", response["broadcast"])
            response = response.get("next")
        if response and response.get("type") in ("init_result", "hand_start"):
            if response.get("human_infos"):
                self._event("human_infos", response["human_infos"])
            if response.get("broadcast"):
                self._event("broadcast", response["broadcast"])
            response = response.get("next")
        return response

    def _initialize_backend(self) -> None:
        initializer = getattr(self.backend, "initialize_players", None)
        if callable(initializer):
            initializer(self.game_name, self.players, self.config, self.session_dir)
            self._event("backend_initialized", {
                "backend": type(self.backend).__name__,
                "players": self.players,
            })

    def _decide_and_submit(self, game: Any, obs: dict) -> dict | None:
        retry_context = None
        last_error = None
        for attempt in range(self.max_retries + 1):
            try:
                bot_response = validate_bot_response(
                    self.backend.decide(self.game_name, obs, retry=retry_context)
                )
            except ValueError as exc:
                last_error = str(exc)
                retry_context = (
                    f"上次输出结构不合法: {last_error}。"
                    '请基于同一个 observation 重新输出严格 JSON: {"decision": {...}, "message": "..."}'
                )
                self._event("bot_response_invalid", {
                    "player": obs["player"],
                    "action": obs["action"],
                    "attempt": attempt + 1,
                    "error": last_error,
                })
                if attempt >= self.max_retries:
                    raise RuntimeError(
                        f"{obs['player']} returned invalid bot response after {attempt + 1} attempts: {last_error}"
                    )
                continue

            self._record_decision(obs["player"], obs["action"], bot_response)
            response = self._normalize_response(
                game.handle(
                    obs["player"],
                    {
                        **copy.deepcopy(bot_response["decision"]),
                        "message": bot_response["message"],
                    },
                )
            )

            if response and response.get("type") == "error":
                last_error = response.get("message", "engine rejected decision")
                retry_context = (
                    f"引擎拒绝了上次行动: {last_error}。"
                    "请基于同一个 observation 重新选择一个合法行动。"
                )
                self._event("engine_rejected_decision", {
                    "player": obs["player"],
                    "action": obs["action"],
                    "attempt": attempt + 1,
                    "error": last_error,
                })
                if attempt >= self.max_retries:
                    raise RuntimeError(
                        f"{obs['player']} decision rejected after {attempt + 1} attempts: {last_error}"
                    )
                continue

            return response

        raise RuntimeError(f"{obs['player']} failed to produce an accepted decision: {last_error}")

    def _record_observation(self, obs: dict) -> None:
        self.observation_count += 1
        name = f"{self.observation_count:04d}_{safe_name(obs['player'], fallback_prefix='player')}.json"
        rel_path = Path("observations") / name
        write_json(self.session_dir / rel_path, obs)
        self._event("observation", {
            "player": obs["player"],
            "action": obs["action"],
            "path": str(rel_path).replace("\\", "/"),
        })

    def _record_decision(self, player: str, action: str, bot_response: dict) -> None:
        self.decision_count += 1
        name = f"{self.decision_count:04d}_{safe_name(player, fallback_prefix='player')}.json"
        rel_path = Path("decisions") / name
        payload = {"player": player, "action": action, **bot_response}
        write_json(self.session_dir / rel_path, payload)
        self._event("decision", {
            "player": player,
            "action": action,
            "decision": bot_response["decision"],
            "message": bot_response["message"],
            "path": str(rel_path).replace("\\", "/"),
        })

    def _event(self, event_type: str, data: Any) -> None:
        self.event_seq += 1
        append_jsonl(self.session_dir / "events.jsonl", {
            "seq": self.event_seq,
            "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "type": event_type,
            "data": data,
        })

    def _build_summary(self, result: dict, steps: int) -> dict:
        return {
            "session_dir": str(self.session_dir),
            "game": self.game_name,
            "players": self.players,
            "winner": result.get("winner"),
            "result": result.get("result", {}),
            "score": result.get("result", {}).get("score"),
            "roles": result.get("result", {}).get("roles"),
            "quest_history": result.get("result", {}).get("quest_history"),
            "vote_rounds": len(result.get("result", {}).get("vote_history", [])),
            "decision_count": self.decision_count,
            "observation_count": self.observation_count,
            "steps": steps,
        }

    def _write_status(self, status: str, summary: dict | None = None) -> None:
        payload = {"status": status, "game": self.game_name, "players": self.players}
        if summary is not None:
            payload["summary"] = summary
        write_json(self.session_dir / "status.json", payload)
