from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from acrpg.core.bot import BotContext
from acrpg.core.types import PlayerView


ROOT = Path(__file__).resolve().parents[3]


def build_codex_prompt(context: BotContext, view: PlayerView | None = None) -> str:
    strategy = max(1, min(5, int(context.player.strategy)))
    rules = ROOT / "acrpg" / "games" / "avalon" / "rules.md"
    roles = ROOT / "acrpg" / "games" / "avalon" / "roles.md"
    strategy_file = ROOT / "strategies" / "avalon" / f"level_{strategy}.md"
    if view is not None and context.turn_index > 0:
        return _build_followup_prompt(context, view, rules, roles, strategy_file)
    lines = [
        f"You are ACRPG AI player {context.player.id}.",
        "Game module: avalon",
        f"Session: {context.session_id}",
        "",
        "Public persona:",
        f"- table name: {context.player.name}",
        f"- style: {context.player.style or '自然'}",
        f"- persona: {context.player.persona or '普通玩家'}",
        f"- strategy level: {context.player.strategy}/5",
        f"- chaos/drama: {context.player.chaos}/5",
        f"- talkativeness: {context.player.talkativeness}/5",
        f"- fallible reasoning: {context.player.fallibility}/5",
        "",
        "Module references:",
        f"- rules: {rules}",
        f"- roles: {roles}",
        f"- strategy: {strategy_file}",
        "",
        "Persistent player files:",
        f"- identity: {context.identity_file or 'not available'}",
        f"- memory: {context.memory_file or 'not available'}",
        f"- affect: {context.affect_file or 'not available'}",
        f"- relations: {context.relations_file or 'not available'}",
        "",
        "Read the module references and persistent files when you need game rules, strategy, or continuity.",
        "All current game facts must come from the engine observation, not from guessed hidden state.",
        "Player ids such as P1/P2 are machine identifiers only. Use table names in public speech.",
        "When a legal action requires ids, submit those ids exactly, but do not speak as if players are named by ids.",
        "Speak in natural Chinese. Match the public theme, your table name, and your persona.",
        "Higher talkativeness means more table speech; lower talkativeness means short, pointed speech.",
        "Higher chaos/drama allows more emotional or theatrical wording, but your submitted action must stay legal.",
        "Higher fallible reasoning allows imperfect suspicion or uncertainty, but do not invent hidden facts.",
        "",
        "Human table presence:",
        "- Do not sound like a neutral analyst summarizing the whole table.",
        "- Speak with one immediate social intention: defend, pressure, test, deflect, concede, or stay brief.",
        "- Let recent pressure, irritation, trust, or embarrassment color the wording, but keep it grounded in visible facts.",
        "- Avoid repeating stock openings like 我认为, 从逻辑上, or 综上 every turn.",
        "",
        "Avalon strategy constraints:",
        "- Blue players should avoid direct role claims unless there is a strong public reason.",
        "- Merlin must hide night knowledge and should frame reads as public logic.",
        "- Percival should protect both possible Merlin candidates and avoid exposing the exact pair too early.",
        "- Loyal servants should reason from votes, teams, and speeches only.",
        "- Red players should blend into public reasoning and never reveal coordination or night knowledge.",
        "- Public speech may pressure, bluff, or hedge, but it must not quote private fields directly.",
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
        "Optionally include memory_update as one concise sentence about what you should remember next turn.",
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


def _build_followup_prompt(
    context: BotContext,
    view: PlayerView,
    rules: Path,
    roles: Path,
    strategy_file: Path,
) -> str:
    lines = [
        f"You are continuing as ACRPG Avalon player {context.player.id} ({context.player.name}).",
        f"Session: {context.session_id}. Turn index for you: {context.turn_index}.",
        "",
        "Before deciding, use these persistent files for continuity:",
        f"- identity: {context.identity_file or 'not available'}",
        f"- memory: {context.memory_file or 'not available'}",
        f"- affect: {context.affect_file or 'not available'}",
        f"- relations: {context.relations_file or 'not available'}",
        "",
        "Reference files if needed:",
        f"- rules: {rules}",
        f"- roles: {roles}",
        f"- strategy: {strategy_file}",
        "",
        "Current request:",
        json.dumps(_request_payload(view), ensure_ascii=False, indent=2),
        "",
        "Current public snapshot:",
        json.dumps(_public_snapshot(view), ensure_ascii=False, indent=2),
        "",
        "Your private state:",
        json.dumps(view.private, ensure_ascii=False, indent=2),
        "",
        "Recent public updates:",
        json.dumps(_recent_updates(view), ensure_ascii=False, indent=2),
        "",
        "Speech guidance:",
        "- Sound like the same player under live table pressure, not a fresh commentator.",
        "- Use one dominant intention in public speech; do not fully explain every inference.",
        "- It is okay to hedge, be terse, get mildly defensive, needle someone, or visibly change your mind when recent events justify it.",
        "- Never quote private role knowledge directly in public speech.",
        "- Keep legal action ids exact even when public speech uses table names.",
        "",
        'Return JSON shaped as {"decision": {"action": "...", "team": [], "target": ""}, "message": "...", "thoughts": "...", "memory_update": "..."}',
        "memory_update should be one concise private note for your next turn. Do not include markdown fences.",
    ]
    return "\n".join(lines)


def script_decide(player_id: str, view: PlayerView) -> dict[str, Any]:
    role = view.private["role"]
    side = view.private["side"]
    profile = _profile_for(player_id, view)
    name = profile.get("name", player_id)
    action = view.action
    if action == "nominate_team":
        spec = view.legal_actions[0]
        team = list(spec["players"])[: int(spec["size"])]
        team_names = [_name_for(member, view) for member in team]
        return {
            "decision": {"action": "nominate_team", "team": team, "target": ""},
            "message": f"我先点{ '、'.join(team_names) }上任务，看看第一轮水温。",
            "thoughts": f"我是{name}，身份是{role}/{side}；脚本路径选择首个合法队伍以保证回归稳定。",
        }
    if action == "discuss":
        return {
            "decision": {"action": "speak", "team": [], "target": ""},
            "message": f"{name}觉得先看投票，不急着把话说死；这轮队伍过不过都能留下信息。",
            "thoughts": f"我是{role}；讨论阶段只给公开推理，不泄露私有信息。",
        }
    if action == "vote_team":
        return {
            "decision": {"action": "approve", "team": [], "target": ""},
            "message": "我赞成，先让任务跑起来。",
            "thoughts": f"我是{role}；为了烟测推进，选择赞成。",
        }
    if action == "quest_card":
        choices = {item["action"] for item in view.legal_actions}
        choice = "fail" if "fail" in choices else "success"
        return {
            "decision": {"action": choice, "team": [], "target": ""},
            "message": "",
            "thoughts": f"我是{role}；合法任务牌是{sorted(choices)}，脚本选择{choice}。",
        }
    if action == "assassinate":
        target = view.legal_actions[0]["target"]
        return {
            "decision": {"action": "assassinate", "team": [], "target": target},
            "message": f"我刺杀{_name_for(target, view)}。",
            "thoughts": f"我是{role}；脚本选择第一个合法蓝方目标{target}。",
        }
    raise RuntimeError(f"avalon script bot cannot decide for action: {action}")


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
            "current_team_names": [name_by_id.get(player_id, player_id) for player_id in view.public.get("current_team", [])],
            "leader_name": name_by_id.get(view.public.get("leader"), view.public.get("leader")),
        },
        "public": view.public,
        "private": view.private,
        "legal_actions": view.legal_actions,
        "message": view.message,
    }


def _request_payload(view: PlayerView) -> dict[str, Any]:
    return {
        "request_id": view.request_id,
        "action": view.action,
        "message": view.message,
        "legal_actions": view.legal_actions,
    }


def _public_snapshot(view: PlayerView) -> dict[str, Any]:
    public = view.public
    leader = public.get("leader")
    return {
        "game": public.get("game"),
        "theme": public.get("theme", ""),
        "setting": public.get("setting", ""),
        "phase": public.get("phase"),
        "round": public.get("round"),
        "attempt": public.get("attempt"),
        "score": public.get("score"),
        "quest_sizes": public.get("quest_sizes"),
        "protected_quest": public.get("protected_quest"),
        "reject_count": public.get("reject_count"),
        "max_rejects": public.get("max_rejects"),
        "leader": leader,
        "leader_name": _name_for(leader, view) if leader else None,
        "current_team": public.get("current_team", []),
        "current_team_names": [_name_for(player_id, view) for player_id in public.get("current_team", [])],
        "players": public.get("players", []),
    }


def _recent_updates(view: PlayerView) -> dict[str, Any]:
    public = view.public
    return {
        "recent_chat": public.get("chat_log", [])[-8:],
        "recent_votes": public.get("vote_history", [])[-3:],
        "recent_quests": public.get("quest_history", [])[-3:],
    }


def _profile_for(player_id: str, view: PlayerView) -> dict[str, Any]:
    for player in view.public.get("players", []):
        if player.get("id") == player_id:
            return player
    return {"id": player_id, "name": player_id}


def _name_for(player_id: str, view: PlayerView) -> str:
    return str(_profile_for(player_id, view).get("name") or player_id)
