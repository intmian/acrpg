import tempfile
from pathlib import Path
import unittest

from acrpg.core.types import PlayerView
from acrpg.workers.codex_cli import CodexCliWorker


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


if __name__ == "__main__":
    unittest.main()
