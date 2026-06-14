from __future__ import annotations

from dataclasses import asdict, is_dataclass
import json
from pathlib import Path
import shutil
import subprocess
from typing import Any, Callable

from acrpg.core.types import PlayerView
from acrpg.server.gateway import PlayerGateway


Runner = Callable[[list[str], Path, str], None]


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
    ):
        self.player_id = player_id
        self.token = token
        self.session_id = session_id
        self.root = Path(root)
        self.workspace = self.root / player_id
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.command = list(command or [_default_codex_command()])
        self.model = model
        self.thinking = thinking
        self.runner = runner or _run_codex_exec
        self.status = "created"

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

    def build_initial_prompt(self) -> str:
        lines = [
            f"You are ACRPG player {self.player_id}.",
            f"Session: {self.session_id}",
        ]
        if self.model or self.thinking:
            lines.extend(
                [
                    "",
                    "Admin AI configuration:",
                    f"model: {self.model or 'default'}",
                    f"thinking: {self.thinking or 'default'}",
                ]
            )
        lines.extend(
            [
                "",
                "You may only use the player gateway commands. Do not read global session files.",
                "",
                "Gateway token:",
                self.token,
                "",
                "Useful commands:",
                f"acrpg player view --token {self.token}",
                f"acrpg player events --token {self.token} --since 0",
                f"acrpg player legal-actions --token {self.token} --request-id <request_id>",
                (
                    "acrpg player submit --token "
                    f"{self.token} --request-id <request_id> --response-file response.json"
                ),
                "",
                (
                    'Responses must be JSON shaped as {"decision": {...}, "message": "...", '
                    '"thoughts": "..."} when submitted.'
                ),
                "The message is public. The thoughts field is visible only to the spectator/admin view.",
            ]
        )
        return "\n".join(lines)

    def start(self) -> None:
        self.status = "ready"

    def decide(self, gateway: PlayerGateway, token: str, request_id: str) -> dict:
        return self.decide_from_view(gateway.view(token, request_id))

    def decide_from_view(self, view: PlayerView) -> dict:
        schema_file = (self.workspace / "response.schema.json").resolve()
        output_file = (self.workspace / f"{view.request_id or 'response'}.json").resolve()
        schema_file.write_text(json.dumps(_response_schema(), indent=2), encoding="utf-8")
        if output_file.exists():
            output_file.unlink()

        command = self.build_exec_command(schema_file, output_file)
        prompt = self._decision_prompt(view)
        self.runner(command, self.workspace, prompt)
        if not output_file.exists():
            raise RuntimeError("codex exec did not write a response file")
        return _parse_response(output_file.read_text(encoding="utf-8"))

    def stop(self) -> None:
        self.status = "stopped"

    def _decision_prompt(self, view: PlayerView) -> str:
        payload = _jsonable(view)
        return "\n".join(
            [
                self.build_initial_prompt(),
                "",
                "Current engine observation follows as JSON. All game facts must come from this observation.",
                json.dumps(payload, ensure_ascii=False, indent=2),
                "",
                "Choose exactly one legal action. Return only the structured JSON requested by the schema.",
                'Always include decision.action, decision.team, and decision.target. Use [] for unused team and "" for unused target.',
                "Do not include markdown fences.",
            ]
        )


def _run_codex_exec(command: list[str], cwd: Path, prompt: str) -> None:
    result = subprocess.run(
        command + ["-"],
        cwd=cwd,
        input=prompt,
        text=True,
        check=False,
        capture_output=True,
    )
    if result.returncode != 0:
        raise RuntimeError(
            "codex exec failed with exit "
            f"{result.returncode}\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
        )


def _default_codex_command() -> str:
    return shutil.which("codex.cmd") or shutil.which("codex.exe") or shutil.which("codex") or "codex"


def _response_schema() -> dict[str, Any]:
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
        },
    }


def _jsonable(value: Any) -> Any:
    if is_dataclass(value):
        return {key: _jsonable(item) for key, item in asdict(value).items()}
    if isinstance(value, list):
        return [_jsonable(item) for item in value]
    if isinstance(value, dict):
        return {key: _jsonable(item) for key, item in value.items()}
    return value


def _parse_response(raw: str) -> dict[str, Any]:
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
    }
