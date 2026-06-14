from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from acrpg.core.bot import BotContext, CodexBotRuntime, PromptBuilder, Runner, generic_codex_prompt
from acrpg.core.types import PlayerConfig, PlayerView
from acrpg.server.gateway import PlayerGateway


class CodexCliWorker:
    def __init__(
        self,
        player_id: str,
        token: str,
        session_id: str,
        root: Path,
        command: list[str] | None = None,
        model: str | None = None,
        thinking: str | None = None,
        runner: Runner | None = None,
        player_config: PlayerConfig | None = None,
        prompt_builder: PromptBuilder | None = None,
    ):
        self.player_id = player_id
        self.token = token
        self.session_id = session_id
        self.root = Path(root)
        self.workspace = self.root / player_id
        self.player_config = player_config or PlayerConfig(id=player_id, name=player_id, type="codex-cli")
        self.prompt_builder = prompt_builder or generic_codex_prompt
        self.turn_index = 0
        self.identity_file = self.workspace / "identity.md"
        self.memory_file = self.workspace / "memory.md"
        self.affect_file = self.workspace / "affect.json"
        self.relations_file = self.workspace / "relations.json"
        self.runtime = CodexBotRuntime(
            self.workspace,
            command=command,
            model=model,
            thinking=thinking,
            runner=runner,
        )
        self._ensure_state_files()
        self.status = "created"

    @property
    def command(self) -> list[str]:
        return self.runtime.command

    @property
    def model(self) -> str | None:
        return self.runtime.model

    @property
    def thinking(self) -> str | None:
        return self.runtime.thinking

    def build_command(self) -> list[str]:
        return self.runtime.build_command()

    def build_exec_command(self, schema_file: Path, output_file: Path) -> list[str]:
        return self.runtime.build_exec_command(schema_file, output_file)

    def build_initial_prompt(self) -> str:
        return self.prompt_builder(self._context(), None)

    def start(self) -> None:
        self.status = "ready"

    def decide(self, gateway: PlayerGateway, token: str, request_id: str) -> dict:
        return self.decide_from_view(gateway.view(token, request_id))

    def decide_from_view(self, view: PlayerView) -> dict:
        prompt = self.prompt_builder(self._context(), view)
        response = self.runtime.run_structured(prompt, f"{view.request_id or 'response'}.json")
        self._record_turn(view, response)
        self.turn_index += 1
        return response

    def stop(self) -> None:
        self.status = "stopped"

    def _context(self) -> BotContext:
        return BotContext(
            player=self.player_config,
            token=self.token,
            session_id=self.session_id,
            model=self.model,
            thinking=self.thinking,
            workspace=str(self.workspace.resolve()),
            identity_file=str(self.identity_file.resolve()),
            memory_file=str(self.memory_file.resolve()),
            affect_file=str(self.affect_file.resolve()),
            relations_file=str(self.relations_file.resolve()),
            turn_index=self.turn_index,
        )

    def _ensure_state_files(self) -> None:
        if not self.identity_file.exists():
            self.identity_file.write_text(self._identity_text(), encoding="utf-8")
        if not self.memory_file.exists():
            self.memory_file.write_text(
                "\n".join(
                    [
                        "# Player Memory",
                        "",
                        "Keep this concise. Preserve stable suspicions, relationship shifts, public claims already made, and emotional residue from recent table conflict.",
                        "",
                    ]
                ),
                encoding="utf-8",
            )
        if not self.affect_file.exists():
            self._write_json(
                self.affect_file,
                {
                    "confidence": 0.5,
                    "pressure": 0.2,
                    "irritation": 0.1,
                    "defensiveness": 0.1,
                    "impulsiveness": _scale(self.player_config.chaos, 0.05, 0.45),
                    "talkativeness": self.player_config.talkativeness,
                    "fallibility": self.player_config.fallibility,
                },
            )
        if not self.relations_file.exists():
            self._write_json(self.relations_file, {})

    def _identity_text(self) -> str:
        return "\n".join(
            [
                "# Player Identity",
                "",
                f"- player_id: {self.player_config.id}",
                f"- table_name: {self.player_config.name}",
                f"- session_id: {self.session_id}",
                f"- strategy: {self.player_config.strategy}/5",
                f"- chaos/drama: {self.player_config.chaos}/5",
                f"- style: {self.player_config.style or 'default'}",
                f"- persona: {self.player_config.persona or 'ordinary player'}",
                f"- talkativeness: {self.player_config.talkativeness}/5",
                f"- fallibility: {self.player_config.fallibility}/5",
                "",
                "Use this as stable roleplay continuity. Public speech should sound like the same person across turns, not a fresh analysis each time.",
            ]
        )

    def _record_turn(self, view: PlayerView, response: dict[str, Any]) -> None:
        self._update_affect_and_relations(view, response)
        lines = self.memory_file.read_text(encoding="utf-8").splitlines()
        public_message = str(response.get("message", "")).strip()
        thoughts = str(response.get("thoughts", "")).strip()
        memory_update = str(response.get("memory_update", "")).strip()
        decision = response.get("decision", {})
        entry = [
            "",
            f"## Turn {self.turn_index + 1}: {view.action or 'observe'} ({view.request_id or 'no-request'})",
            f"- decision: {json.dumps(decision, ensure_ascii=False)}",
        ]
        if public_message:
            entry.append(f"- public_message: {public_message}")
        if thoughts:
            entry.append(f"- private_thoughts: {thoughts}")
        if memory_update:
            entry.append(f"- memory_update: {memory_update}")
        self.memory_file.write_text("\n".join(_trim_memory(lines + entry)) + "\n", encoding="utf-8")

    def _update_affect_and_relations(self, view: PlayerView, response: dict[str, Any]) -> None:
        affect = self._read_json(self.affect_file, {})
        relations = self._read_json(self.relations_file, {})
        players = view.public.get("players", [])
        player_ids = [player.get("id") for player in players if player.get("id")]
        for player_id in player_ids:
            if player_id == self.player_id:
                continue
            relations.setdefault(
                player_id,
                {"trust": 0.0, "suspicion": 0.0, "warmth": 0.0, "grievance": 0.0},
            )

        name = _player_name(self.player_id, players)
        for chat in view.public.get("chat_log", [])[-8:]:
            speaker = chat.get("player")
            message = str(chat.get("message", ""))
            if speaker and speaker != self.player_id and (self.player_id in message or (name and name in message)):
                item = relations.setdefault(
                    speaker,
                    {"trust": 0.0, "suspicion": 0.0, "warmth": 0.0, "grievance": 0.0},
                )
                item["grievance"] = _clamp(item.get("grievance", 0.0) + 0.08)
                affect["pressure"] = _clamp(affect.get("pressure", 0.2) + 0.06)
                affect["defensiveness"] = _clamp(affect.get("defensiveness", 0.1) + 0.05)

        for vote in view.public.get("vote_history", [])[-3:]:
            team = set(vote.get("team", []))
            votes = vote.get("votes", {})
            if self.player_id in team and vote.get("reject_count", 0) >= vote.get("approve_count", 0):
                affect["irritation"] = _clamp(affect.get("irritation", 0.1) + 0.05)
            for voter, action in votes.items():
                if voter == self.player_id or voter not in relations:
                    continue
                if self.player_id in team and action == "reject":
                    relations[voter]["grievance"] = _clamp(relations[voter].get("grievance", 0.0) + 0.04)
                if self.player_id in team and action == "approve":
                    relations[voter]["warmth"] = _clamp(relations[voter].get("warmth", 0.0) + 0.03)

        for quest in view.public.get("quest_history", [])[-3:]:
            team = quest.get("team", [])
            if quest.get("success"):
                for member in team:
                    if member in relations:
                        relations[member]["trust"] = _clamp(relations[member].get("trust", 0.0) + 0.04)
                if self.player_id in team:
                    affect["confidence"] = _clamp(affect.get("confidence", 0.5) + 0.04)
            else:
                for member in team:
                    if member in relations:
                        relations[member]["suspicion"] = _clamp(relations[member].get("suspicion", 0.0) + 0.08)
                if self.player_id in team:
                    affect["pressure"] = _clamp(affect.get("pressure", 0.2) + 0.08)
                    affect["defensiveness"] = _clamp(affect.get("defensiveness", 0.1) + 0.06)

        message = str(response.get("message", "")).strip()
        if not message:
            affect["pressure"] = _clamp(affect.get("pressure", 0.2) + 0.02)
        elif len(message) > 80:
            affect["confidence"] = _clamp(affect.get("confidence", 0.5) + 0.02)

        self._write_json(self.affect_file, affect)
        self._write_json(self.relations_file, relations)

    @staticmethod
    def _read_json(path: Path, default: Any) -> Any:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            return default

    @staticmethod
    def _write_json(path: Path, payload: Any) -> None:
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _trim_memory(lines: list[str], max_lines: int = 120) -> list[str]:
    if len(lines) <= max_lines:
        return lines
    header = lines[:4]
    tail = lines[-(max_lines - len(header) - 2) :]
    return header + ["", "_Older turn detail trimmed; keep stable conclusions in later notes._"] + tail


def _player_name(player_id: str, players: list[dict[str, Any]]) -> str:
    for player in players:
        if player.get("id") == player_id:
            return str(player.get("name") or "")
    return ""


def _scale(value: int, low: float, high: float) -> float:
    value = max(1, min(5, int(value)))
    return low + (high - low) * ((value - 1) / 4)


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, float(value)))
