from __future__ import annotations

from pathlib import Path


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
    ):
        self.player_id = player_id
        self.token = token
        self.session_id = session_id
        self.root = Path(root)
        self.workspace = self.root / player_id
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.command = list(command or ["codex"])
        self.model = model
        self.thinking = thinking
        self.status = "created"

    def build_command(self) -> list[str]:
        command = list(self.command)
        if self.model:
            command.extend(["--model", self.model])
        if self.thinking:
            command.extend(["-c", f'model_reasoning_effort="{self.thinking}"'])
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
        raise RuntimeError(
            "Codex CLI worker requires a machine-stable interactive command mode before automatic start is enabled."
        )

    def stop(self) -> None:
        self.status = "stopped"
