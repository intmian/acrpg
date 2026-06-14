"""Admin-side helpers for Codex-backed bot subagents."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from acrpg.names import safe_name, unique_safe_name
from acrpg.session import read_json, write_json


REPO_ROOT = Path(__file__).resolve().parent.parent

GAME_RESOURCES = {
    "avalon": [Path("阿瓦隆") / "rules.md", Path("阿瓦隆") / "roles.md"],
    "texas_holdem": [Path("德州") / "rules.md", Path("德州") / "roles.md"],
}


def _display_path(path: Path) -> str:
    return str(path).replace("\\", "/")


def _player_value(config: dict, key: str, player: str, default: Any) -> Any:
    values = config.get(key, {})
    if isinstance(values, dict):
        return values.get(player, default)
    return default


def strategy_paths(game_name: str, player: str, config: dict) -> list[Path]:
    level = int(_player_value(config, "strategies", player, 3))
    level = max(1, min(5, level))
    paths = [Path("strategies") / game_name / f"level_{level}.md"]

    if game_name == "texas_holdem":
        style = _player_value(config, "styles", player, None)
        if style:
            paths.append(Path("strategies") / game_name / "styles" / f"{style}.md")

    return paths


def build_bot_initial_prompt(
    game_name: str,
    player: str,
    config: dict,
    repo_root: Path | None = None,
) -> str:
    """Build the one-time initialization prompt for a persistent game subagent."""
    root = Path(repo_root or REPO_ROOT)
    strategy = int(_player_value(config, "strategies", player, 3))
    chaos = int(_player_value(config, "chaos_values", player, 1))
    style = _player_value(config, "styles", player, None)

    resources = GAME_RESOURCES.get(game_name, [])
    resource_lines = [
        f"- {_display_path(path)} ({_display_path(root / path)})"
        for path in resources
    ]
    strategy_lines = [
        f"- {_display_path(path)} ({_display_path(root / path)})"
        for path in strategy_paths(game_name, player, config)
    ]

    style_line = f"\n- style: {style}" if style else ""
    return "\n".join(
        [
            f"你是 ACRPG 单局 bot 玩家 `{player}`。",
            "",
            "## 固定设定",
            f"- game: {game_name}",
            f"- player: {player}",
            f"- strategy: {strategy}",
            f"- chaos: {chaos}{style_line}",
            "",
            "## 初始化阅读资料",
            "先阅读这些游戏资料，只把它们作为开局知识，不要当作隐藏状态：",
            *resource_lines,
            "",
            "再阅读你的策略资料：",
            *strategy_lines,
            "",
            "## 单局记忆",
            "本局中你依靠自己的对话上下文记忆局势、怀疑对象、推理和风格。",
            "不要要求 Admin 恢复你的记忆；不要要求 Admin 提供 observation 之外的信息。",
            "",
            "## 每次被激活时",
            "Admin 只会给你属于你自己的 engine observation。你必须只基于该 observation 决策。",
            "只输出严格 JSON，不要输出 Markdown，不要解释：",
            '{"decision": {"action": "..."}, "message": "公开发言，可为空字符串"}',
        ]
    )


class FileSubagentBackend:
    """File adapter for Codex Admin tool-layer subagents.

    The Python runner cannot call Codex's subagent tools directly. This backend
    writes a request file and waits for the Admin layer to ask the matching
    persistent subagent, then write the response file.
    """

    def __init__(self, session_dir: Path, timeout: float = 300, poll_interval: float = 1):
        self.session_dir = Path(session_dir)
        self.timeout = timeout
        self.poll_interval = poll_interval
        self.request_seq = 0

    def initialize_players(self, game_name: str, players: list[str], config: dict, session_dir: Path) -> None:
        self.session_dir = Path(session_dir)
        registry = {}
        used_dirs: dict[str, str] = {}
        for player in players:
            player_key = unique_safe_name(player, used_dirs, fallback_prefix="player")
            player_dir = self.session_dir / "subagents" / player_key
            prompt_path = player_dir / "init_prompt.md"
            write_json(player_dir / "player.json", {"player": player, "player_key": player_key, "game": game_name})
            prompt_path.parent.mkdir(parents=True, exist_ok=True)
            prompt_path.write_text(
                build_bot_initial_prompt(game_name, player, config),
                encoding="utf-8",
            )
            registry[player] = {
                "player": player,
                "player_key": player_key,
                "prompt_path": str(prompt_path),
                "request_dir": str(self.session_dir / "subagent_requests"),
                "response_dir": str(self.session_dir / "subagent_responses"),
            }
        write_json(self.session_dir / "subagents" / "registry.json", registry)

    def decide(self, game_name: str, observation: dict, retry: str | None = None) -> dict:
        request_path = self.write_request(game_name, observation, retry=retry)
        return self.read_response(request_path)

    def write_request(self, game_name: str, observation: dict, retry: str | None = None) -> Path:
        self.request_seq += 1
        player = observation["player"]
        name = f"{self.request_seq:04d}_{safe_name(player, fallback_prefix='player')}.json"
        request_path = self.session_dir / "subagent_requests" / name
        response_path = self.session_dir / "subagent_responses" / name
        payload = {
            "type": "subagent_decision_request",
            "game": game_name,
            "player": player,
            "action": observation.get("action"),
            "retry": retry,
            "observation": observation,
            "response_path": str(response_path),
            "instructions": 'Ask the same persistent bot subagent and write strict JSON shaped as {"decision": {...}, "message": "..."} to response_path.',
        }
        write_json(request_path, payload)
        return request_path

    def read_response(self, request_path: Path) -> dict:
        request = read_json(Path(request_path))
        response_path = Path(request["response_path"])
        deadline = time.monotonic() + self.timeout
        while not response_path.exists():
            if time.monotonic() >= deadline:
                raise TimeoutError(f"timed out waiting for subagent response: {response_path}")
            time.sleep(self.poll_interval)
        return read_json(response_path)
