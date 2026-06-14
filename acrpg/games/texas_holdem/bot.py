from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from acrpg.core.bot import BotContext
from acrpg.core.types import PlayerView


ROOT = Path(__file__).resolve().parents[3]
TEXAS_STYLES = {"TAG", "LAG", "Rock", "Maniac", "Calling Station"}


def build_codex_prompt(context: BotContext, view: PlayerView | None = None) -> str:
    strategy = max(1, min(5, int(context.player.strategy)))
    style = context.player.style if context.player.style in TEXAS_STYLES else "TAG"
    rules = ROOT / "acrpg" / "games" / "texas_holdem" / "rules.md"
    roles = ROOT / "acrpg" / "games" / "texas_holdem" / "roles.md"
    strategy_file = ROOT / "strategies" / "texas_holdem" / f"level_{strategy}.md"
    style_file = ROOT / "strategies" / "texas_holdem" / "styles" / f"{style}.md"
    lines = [
        f"You are ACRPG AI player {context.player.id}.",
        "Game module: texas_holdem",
        f"Session: {context.session_id}",
        "",
        "Public persona:",
        f"- table name: {context.player.name}",
        f"- style: {context.player.style or style}",
        f"- persona: {context.player.persona or '普通牌手'}",
        f"- strategy level: {context.player.strategy}/5",
        f"- chaos/drama: {context.player.chaos}/5",
        f"- talkativeness: {context.player.talkativeness}/5",
        f"- fallible reasoning: {context.player.fallibility}/5",
        "",
        "Module references:",
        f"- rules: {rules}",
        f"- roles: {roles}",
        f"- strategy: {strategy_file}",
        f"- style: {style_file}",
        "",
        "Read the module references when you need game rules or strategic guidance.",
        "All current game facts must come from the engine observation, not from guessed hidden state.",
        "Player ids such as P1/P2 are machine identifiers only. Use table names in public speech.",
        "When a legal action requires ids, submit those ids exactly, but do not speak as if players are named by ids.",
        "Speak in natural Chinese. Match the public theme, your table name, and your persona.",
        "Higher talkativeness means more table speech; lower talkativeness means short, pointed speech.",
        "Higher chaos/drama allows more theatrical table image, but your submitted action must stay legal.",
        "Higher fallible reasoning allows imperfect reads, but do not invent cards or hidden actions.",
        "",
        "Gateway token:",
        context.token,
        "",
        "Player-scoped commands:",
        f"acrpg player view --token {context.token}",
        f"acrpg player events --token {context.token} --since 0",
        f"acrpg player legal-actions --token {context.token} --request-id <request_id>",
        (
            "acrpg player submit --token "
            f"{context.token} --request-id <request_id> --response-file response.json"
        ),
        "",
        'Return JSON shaped as {"decision": {"action": "...", "team": [], "target": ""}, "message": "...", "thoughts": "..."}',
        "The message is public table speech. The thoughts field is private spectator trace.",
    ]
    if context.model or context.thinking:
        lines.extend(["", f"model: {context.model or 'default'}", f"thinking: {context.thinking or 'default'}"])
    if view is not None:
        theme = view.public.get("theme")
        setting = view.public.get("setting")
        lines.extend(
            [
                "",
                f"Current public roster: {theme or '未设定'}",
                f"Current public setting: {setting or '未设定'}",
                "Current engine observation:",
                json.dumps(_view_payload(view), ensure_ascii=False, indent=2),
                "",
                "Choose exactly one legal action. Do not include markdown fences.",
            ]
        )
    return "\n".join(lines)


def script_decide(player_id: str, view: PlayerView) -> dict[str, Any]:
    cards = ", ".join(view.private.get("hole_cards", []))
    if view.action != "texas_action":
        raise RuntimeError(f"texas_holdem script bot cannot decide for action: {view.action}")
    name = _name_for(player_id, view)
    return {
        "decision": {"action": "check", "team": [], "target": ""},
        "message": f"{name}选择过牌，先把局面看到摊牌。",
        "thoughts": f"我的手牌是 {cards}；脚本路径选择 check 以稳定进入摊牌覆盖。",
    }


def _view_payload(view: PlayerView) -> dict[str, Any]:
    players = view.public.get("players", [])
    name_by_id = {player.get("id"): player.get("name") for player in players if player.get("id")}
    return {
        "session_id": view.session_id,
        "player_id": view.player_id,
        "player_name": name_by_id.get(view.player_id, view.player_id),
        "request_id": view.request_id,
        "action": view.action,
        "display": {
            "player_names_by_id": name_by_id,
            "folded_names": [name_by_id.get(player_id, player_id) for player_id in view.public.get("folded", [])],
        },
        "public": view.public,
        "private": view.private,
        "legal_actions": view.legal_actions,
        "message": view.message,
    }


def _name_for(player_id: str, view: PlayerView) -> str:
    for player in view.public.get("players", []):
        if player.get("id") == player_id:
            return str(player.get("name") or player_id)
    return player_id
