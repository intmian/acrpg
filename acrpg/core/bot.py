from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import shutil
import subprocess
from typing import Any, Callable, Optional

from acrpg.core.types import PlayerConfig, PlayerView


Runner = Callable[[list[str], Path, str], None]
PromptBuilder = Callable[["BotContext", Optional[PlayerView]], str]
ScriptPolicy = Callable[[str, PlayerView], dict[str, Any]]


@dataclass(frozen=True)
class BotContext:
    player: PlayerConfig
    token: str
    session_id: str
    model: str | None = None
    thinking: str | None = None
    workspace: str | None = None
    identity_file: str | None = None
    memory_file: str | None = None
    affect_file: str | None = None
    relations_file: str | None = None
    turn_index: int = 0


class CodexBotRuntime:
    def __init__(
        self,
        workspace: Path,
        command: list[str] | None = None,
        model: str | None = None,
        thinking: str | None = None,
        runner: Runner | None = None,
    ):
        self.workspace = Path(workspace)
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.command = list(command or [_default_codex_command()])
        self.model = model
        self.thinking = thinking
        self.runner = runner or _run_codex_exec

    def build_command(self) -> list[str]:
        command = list(self.command)
        if self.model:
            command.extend(["--model", self.model])
        if self.thinking:
            command.extend(["-c", f'model_reasoning_effort="{self.thinking}"'])
        return command

    def build_exec_command(self, schema_file: Path, output_file: Path) -> list[str]:
        command = [self.command[0], "exec"]
        if self.model:
            command.extend(["--model", self.model])
        if self.thinking:
            command.extend(["-c", f'model_reasoning_effort="{self.thinking}"'])
        command.extend(
            [
                "--skip-git-repo-check",
                "--sandbox",
                "read-only",
                "--output-schema",
                str(schema_file),
                "--output-last-message",
                str(output_file),
            ]
        )
        return command

    def run_structured(self, prompt: str, output_name: str) -> dict[str, Any]:
        schema_file = (self.workspace / "response.schema.json").resolve()
        output_file = (self.workspace / output_name).resolve()
        schema_file.write_text(json.dumps(response_schema(), indent=2), encoding="utf-8")
        if output_file.exists():
            output_file.unlink()

        command = self.build_exec_command(schema_file, output_file)
        self.runner(command, self.workspace, prompt)
        if not output_file.exists():
            raise RuntimeError("codex exec did not write a response file")
        return parse_response(output_file.read_text(encoding="utf-8"))


def generic_codex_prompt(context: BotContext, view: PlayerView | None = None) -> str:
    lines = [
        f"You are ACRPG AI player {context.player.id}.",
        f"Session: {context.session_id}",
        "",
        "Public persona:",
        f"- table name: {context.player.name}",
        f"- style: {context.player.style or 'default'}",
        f"- persona: {context.player.persona or 'ordinary player'}",
        f"- strategy level: {context.player.strategy}/5",
        f"- chaos/drama: {context.player.chaos}/5",
        f"- talkativeness: {context.player.talkativeness}/5",
        f"- fallible reasoning: {context.player.fallibility}/5",
    ]
    if context.model or context.thinking:
        lines.extend(
            [
                "",
                "AI runtime configuration:",
                f"model: {context.model or 'default'}",
                f"thinking: {context.thinking or 'default'}",
            ]
        )
    lines.extend(
        [
            "",
            "Use only player-scoped gateway commands. Do not read global session files.",
            "Player ids such as P1/P2 are machine identifiers only. Use table names in public speech.",
            "When a legal action requires ids, submit those ids exactly, but do not speak as if players are named by ids.",
            "",
            "Gateway token:",
            context.token,
            "",
            "Useful commands:",
            f"acrpg player view --token {context.token}",
            f"acrpg player events --token {context.token} --since 0",
            f"acrpg player legal-actions --token {context.token} --request-id <request_id>",
            (
                "acrpg player submit --token "
                f"{context.token} --request-id <request_id> --response-file response.json"
            ),
            "",
            (
                'Responses must be JSON shaped as {"decision": {...}, "message": "...", '
                '"thoughts": "..."} when submitted.'
            ),
            "The message is public. The thoughts field is visible only to the spectator/admin view.",
        ]
    )
    if view is not None:
        lines.extend(
            [
                "",
                "Current engine observation follows as JSON. All game facts must come from this observation.",
                json.dumps(_jsonable_view(view), ensure_ascii=False, indent=2),
                "",
                "Choose exactly one legal action. Return only the structured JSON requested by the schema.",
                (
                    "Always include decision.action, decision.team, and decision.target. "
                    'Use [] for unused team and "" for unused target.'
                ),
                "Do not include markdown fences.",
            ]
        )
    return "\n".join(lines)


def response_schema() -> dict[str, Any]:
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["decision", "message", "thoughts"],
        "properties": {
            "decision": {
                "type": "object",
                "additionalProperties": False,
                "required": ["action", "team", "target"],
                "properties": {
                    "action": {"type": "string"},
                    "team": {"type": "array", "items": {"type": "string"}},
                    "target": {"type": "string"},
                },
            },
            "message": {"type": "string"},
            "thoughts": {"type": "string"},
            "memory_update": {"type": "string"},
        },
    }


def parse_response(raw: str) -> dict[str, Any]:
    text = raw.strip()
    if text.startswith("```"):
        lines = [line for line in text.splitlines() if not line.strip().startswith("```")]
        text = "\n".join(lines).strip()
    payload = json.loads(text)
    if not isinstance(payload.get("decision"), dict):
        raise ValueError("codex response must include decision object")
    return {
        "decision": payload["decision"],
        "message": str(payload.get("message", "")),
        "thoughts": str(payload.get("thoughts", "")),
        "memory_update": str(payload.get("memory_update", "")),
    }


def _run_codex_exec(command: list[str], cwd: Path, prompt: str) -> None:
    try:
        result = subprocess.run(
            command + ["-"],
            cwd=cwd,
            input=prompt,
            text=True,
            check=False,
            capture_output=True,
        )
    except FileNotFoundError as exc:
        executable = exc.filename or command[0]
        raise RuntimeError(
            f"Codex executable not found: {executable}. Install Codex CLI or run an internal script smoke test."
        ) from exc
    if result.returncode != 0:
        raise RuntimeError(
            f"codex exec failed with exit {result.returncode}: {_safe_process_error(result.stderr, result.stdout)}"
        )


def _default_codex_command() -> str:
    return shutil.which("codex.cmd") or shutil.which("codex.exe") or shutil.which("codex") or "codex"


def _safe_process_error(stderr: str, stdout: str) -> str:
    lines = [line.strip() for line in (stderr + "\n" + stdout).splitlines() if line.strip()]
    error_lines = [line for line in lines if line.startswith("ERROR:")]
    if error_lines:
        return " ".join(error_lines[-3:])
    return "Codex CLI returned no structured response; see server logs for process details."


def _jsonable_view(view: PlayerView) -> dict[str, Any]:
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
