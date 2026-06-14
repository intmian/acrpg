import tempfile
from pathlib import Path
import unittest

from acrpg.core.bot import _safe_process_error
from acrpg.games.avalon.bot import build_codex_prompt as build_avalon_prompt
from acrpg.core.types import PlayerConfig
from acrpg.core.types import PlayerView
from acrpg.workers.codex_cli import CodexCliWorker
from acrpg.workers.manager import WorkerManager


class CodexCliWorkerTests(unittest.TestCase):
    def test_codex_cli_worker_builds_isolated_workspace(self):
        root = Path(tempfile.mkdtemp())

        worker = CodexCliWorker(
            player_id="P1",
            token="tok_x",
            session_id="sess_x",
            root=root,
            command=["codex"],
        )
        prompt = worker.build_initial_prompt()

        self.assertIn("tok_x", prompt)
        self.assertIn("acrpg player view", prompt)
        self.assertTrue(root.joinpath("P1").exists())

    def test_codex_cli_worker_builds_model_and_thinking_command(self):
        worker = CodexCliWorker(
            player_id="P1",
            token="tok_x",
            session_id="sess_x",
            root=Path(tempfile.mkdtemp()),
            command=["codex"],
            model="gpt-5.5",
            thinking="xhigh",
        )

        self.assertEqual(
            worker.build_command(),
            ["codex", "--model", "gpt-5.5", "-c", 'model_reasoning_effort="xhigh"'],
        )
        self.assertEqual(
            worker.build_exec_command(Path("schema.json"), Path("response.json")),
            [
                "codex",
                "exec",
                "--model",
                "gpt-5.5",
                "-c",
                'model_reasoning_effort="xhigh"',
                "--skip-git-repo-check",
                "--sandbox",
                "read-only",
                "--output-schema",
                "schema.json",
                "--output-last-message",
                "response.json",
            ],
        )
        self.assertIn("gpt-5.5", worker.build_initial_prompt())
        self.assertIn("xhigh", worker.build_initial_prompt())

    def test_codex_cli_worker_decides_from_exec_response(self):
        calls = []

        def fake_runner(command, cwd, prompt):
            calls.append((command, cwd, prompt))
            output_file = Path(command[-1])
            output_file.write_text(
                '{"decision":{"action":"approve"},"message":"Approve.","thoughts":"The team is acceptable."}',
                encoding="utf-8",
            )

        worker = CodexCliWorker(
            player_id="P1",
            token="tok_x",
            session_id="sess_x",
            root=Path(tempfile.mkdtemp()),
            command=["codex"],
            runner=fake_runner,
        )
        view = PlayerView(
            session_id="sess_x",
            player_id="P1",
            request_id="req_x",
            action="vote_team",
            public={"game": "avalon"},
            private={"role": "忠臣", "side": "blue"},
            legal_actions=[{"action": "approve"}, {"action": "reject"}],
            message="Vote on team P1, P2.",
        )

        response = worker.decide_from_view(view)

        self.assertEqual(response["decision"]["action"], "approve")
        self.assertEqual(response["thoughts"], "The team is acceptable.")
        self.assertEqual(calls[0][1], worker.workspace)
        self.assertIn("vote_team", calls[0][2])
        self.assertIn("The team is acceptable.", worker.memory_file.read_text(encoding="utf-8"))

    def test_avalon_codex_worker_uses_short_followup_prompt_and_memory(self):
        calls = []

        def fake_runner(command, cwd, prompt):
            calls.append(prompt)
            output_file = Path(command[-1])
            output_file.write_text(
                (
                    '{"decision":{"action":"approve","team":[],"target":""},'
                    '"message":"先过，别拖。","thoughts":"This is enough for now.",'
                    '"memory_update":"P2 pushed my team, remember that."}'
                ),
                encoding="utf-8",
            )

        worker = CodexCliWorker(
            player_id="P1",
            token="tok_x",
            session_id="sess_x",
            root=Path(tempfile.mkdtemp()),
            command=["codex"],
            runner=fake_runner,
            player_config=PlayerConfig(id="P1", name="阿青", type="codex-cli", strategy=4),
            prompt_builder=build_avalon_prompt,
        )
        public = {
            "game": "avalon",
            "phase": "voting",
            "round": 1,
            "attempt": 1,
            "score": {"blue": 0, "red": 0},
            "quest_sizes": [2, 3, 2, 3, 3],
            "current_team": ["P1", "P2"],
            "leader": "P1",
            "players": [{"id": "P1", "name": "阿青"}, {"id": "P2", "name": "老周"}],
            "chat_log": [{"round": 1, "phase": "discussion", "player": "P2", "message": "阿青这队有点急。"}],
            "vote_history": [],
            "quest_history": [],
        }
        view = PlayerView(
            session_id="sess_x",
            player_id="P1",
            request_id="req_1",
            action="vote_team",
            public=public,
            private={"role": "忠臣", "side": "blue", "knowledge": {}},
            legal_actions=[{"action": "approve"}, {"action": "reject"}],
            message="Vote on team 阿青, 老周.",
        )

        worker.decide_from_view(view)
        second_view = PlayerView(
            session_id="sess_x",
            player_id="P1",
            request_id="req_2",
            action="vote_team",
            public=public,
            private={"role": "忠臣", "side": "blue", "knowledge": {}},
            legal_actions=[{"action": "approve"}, {"action": "reject"}],
            message="Vote on team 阿青, 老周.",
        )
        worker.decide_from_view(second_view)

        self.assertIn("Current engine observation", calls[0])
        self.assertIn("Current public snapshot", calls[1])
        self.assertNotIn("Current engine observation", calls[1])
        self.assertIn("P2 pushed my team", worker.memory_file.read_text(encoding="utf-8"))
        self.assertTrue(worker.affect_file.exists())
        self.assertTrue(worker.relations_file.exists())

    def test_codex_cli_worker_start_marks_ready(self):
        worker = CodexCliWorker(
            player_id="P1",
            token="tok_x",
            session_id="sess_x",
            root=Path(tempfile.mkdtemp()),
            command=["codex"],
        )

        worker.start()

        self.assertEqual(worker.status, "ready")

    def test_worker_manager_uses_game_module_prompt(self):
        manager = WorkerManager(root=Path(tempfile.mkdtemp()))
        manager.set_game("avalon")
        player = PlayerConfig(id="P1", name="P1", type="codex-cli", strategy=4)

        worker = manager.get_worker(player, token="tok_x", session_id="sess_x")
        prompt = worker.build_initial_prompt()

        self.assertIn("Game module: avalon", prompt)
        self.assertIn("strategies/avalon/level_4.md", prompt)

    def test_codex_error_summary_omits_prompt_body(self):
        summary = _safe_process_error(
            "user\nprivate role: merlin\nERROR: usage limit reached\n",
            "",
        )

        self.assertEqual(summary, "ERROR: usage limit reached")
        self.assertNotIn("merlin", summary)


if __name__ == "__main__":
    unittest.main()
