from __future__ import annotations

from pathlib import Path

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
        self.runtime = CodexBotRuntime(
            self.workspace,
            command=command,
            model=model,
            thinking=thinking,
            runner=runner,
        )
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
        return self.runtime.run_structured(prompt, f"{view.request_id or 'response'}.json")

    def stop(self) -> None:
        self.status = "stopped"

    def _context(self) -> BotContext:
        return BotContext(
            player=self.player_config,
            token=self.token,
            session_id=self.session_id,
            model=self.model,
            thinking=self.thinking,
        )
