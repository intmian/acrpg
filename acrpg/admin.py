"""Admin-facing session utilities for ACRPG CLI."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from acrpg.session import read_json


def list_pending_requests(session_dir: Path) -> list[dict[str, Any]]:
    root = Path(session_dir)
    registry_path = root / "subagents" / "registry.json"
    registry = read_json(registry_path) if registry_path.exists() else {}
    pending = []

    for request_path in sorted((root / "subagent_requests").glob("*.json")):
        request = read_json(request_path)
        response_path = Path(request["response_path"])
        if response_path.exists():
            continue
        player = request.get("player")
        agent_info = registry.get(player, {}) if isinstance(registry, dict) else {}
        pending.append({
            "game": request.get("game"),
            "player": player,
            "action": request.get("action"),
            "retry": request.get("retry"),
            "request_path": str(request_path),
            "response_path": str(response_path),
            "init_prompt_path": agent_info.get("prompt_path"),
        })

    return pending


def render_summary(session_dir: Path) -> str:
    summary = read_json(Path(session_dir) / "game_summary.json")
    lines = [
        f"游戏: {summary.get('game', '?')}",
        f"胜者: {summary.get('winner', '?')}",
    ]
    score = summary.get("score")
    if score:
        lines.append(f"比分: blue={score.get('blue', 0)} red={score.get('red', 0)}")

    quest_history = summary.get("quest_history") or []
    if quest_history:
        lines.append("")
        lines.append("任务记录:")
        for quest in quest_history:
            status = "成功" if quest.get("success") else "失败"
            team = ", ".join(quest.get("team", []))
            lines.append(
                f"第{quest.get('round')}轮: {status} | 队伍: [{team}] | fail={quest.get('fail_count', 0)}"
            )

    roles = summary.get("roles") or {}
    if roles:
        lines.append("")
        lines.append("身份:")
        lines.append(", ".join(f"{player}={role}" for player, role in roles.items()))

    lines.append("")
    lines.append(
        f"决策: {summary.get('decision_count', 0)} | 观察: {summary.get('observation_count', 0)}"
    )
    return "\n".join(lines)
