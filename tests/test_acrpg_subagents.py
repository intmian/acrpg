import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from acrpg.mock_ai import MockAIBackend
from acrpg.cli import main
from acrpg.runner import PureAIRunner
from acrpg.subagents import FileSubagentBackend, build_bot_initial_prompt


class RetryShapeBackend:
    def __init__(self):
        self.mock = MockAIBackend()
        self.initialized = []
        self.calls = []
        self.bad_once = True

    def initialize_players(self, game_name, players, config, session_dir):
        self.initialized.append((game_name, list(players), dict(config), Path(session_dir)))

    def decide(self, game_name, observation, retry=None):
        self.calls.append((observation["player"], observation["action"], retry))
        if self.bad_once:
            self.bad_once = False
            return {"message": "missing decision"}
        return self.mock.decide(game_name, observation, retry=retry)


class EngineRejectBackend:
    def __init__(self):
        self.mock = MockAIBackend()
        self.calls = []
        self.bad_nomination_once = True

    def decide(self, game_name, observation, retry=None):
        self.calls.append((observation["player"], observation["action"], retry))
        if self.bad_nomination_once and observation["action"] == "nominate_team":
            self.bad_nomination_once = False
            return {
                "decision": {
                    "action": "nominate_team",
                    "team": [observation["player"]],
                },
                "message": "故意提交一个人数不对的队伍。",
            }
        return self.mock.decide(game_name, observation, retry=retry)


class AcrpgSubagentBackendTests(unittest.TestCase):
    def test_build_bot_initial_prompt_points_bot_to_rules_and_strategy(self):
        prompt = build_bot_initial_prompt(
            game_name="avalon",
            player="AI-1",
            config={
                "strategies": {"AI-1": 4},
                "chaos_values": {"AI-1": 2},
            },
            repo_root=Path("C:/GITHUB/acrpg"),
        )

        self.assertIn("AI-1", prompt)
        self.assertIn("avalon", prompt)
        self.assertIn("阿瓦隆/rules.md", prompt.replace("\\", "/"))
        self.assertIn("阿瓦隆/roles.md", prompt.replace("\\", "/"))
        self.assertIn("strategies/avalon/level_4.md", prompt.replace("\\", "/"))
        self.assertIn('"decision"', prompt)
        self.assertIn('"message"', prompt)

    def test_runner_initializes_backend_and_retries_bad_json_shape(self):
        with tempfile.TemporaryDirectory() as td:
            players = ["AI-1", "AI-2", "AI-3", "AI-4", "AI-5", "AI-6"]
            backend = RetryShapeBackend()
            runner = PureAIRunner(
                game_name="avalon",
                players=players,
                config={"is_human": {}, "strategies": {p: 3 for p in players}},
                session_dir=Path(td) / "shape-retry",
                seed=20260612,
                backend=backend,
                max_retries=2,
            )

            summary = runner.run()

            self.assertIn(summary["winner"], {"blue", "red"})
            self.assertEqual(len(backend.initialized), 1)
            self.assertEqual(backend.initialized[0][1], players)
            self.assertGreaterEqual(len(backend.calls), 2)
            self.assertIsNone(backend.calls[0][2])
            self.assertIn("decision", backend.calls[1][2])

    def test_runner_retries_engine_rejected_decision_with_same_backend(self):
        with tempfile.TemporaryDirectory() as td:
            players = ["AI-1", "AI-2", "AI-3", "AI-4", "AI-5", "AI-6"]
            backend = EngineRejectBackend()
            runner = PureAIRunner(
                game_name="avalon",
                players=players,
                config={"is_human": {}, "strategies": {p: 3 for p in players}},
                session_dir=Path(td) / "engine-retry",
                seed=20260612,
                backend=backend,
                max_retries=2,
            )

            summary = runner.run()

            self.assertIn(summary["winner"], {"blue", "red"})
            retry_messages = [retry for _, _, retry in backend.calls if retry]
            self.assertTrue(any("队伍人数必须" in retry for retry in retry_messages))

    def test_file_subagent_backend_writes_init_and_reads_response(self):
        with tempfile.TemporaryDirectory() as td:
            session_dir = Path(td) / "codex-file"
            backend = FileSubagentBackend(session_dir=session_dir, timeout=0.01, poll_interval=0)
            players = ["AI-1"]
            config = {"strategies": {"AI-1": 5}, "chaos_values": {"AI-1": 1}}

            backend.initialize_players("avalon", players, config, session_dir)

            init_prompt = session_dir / "subagents" / "AI-1" / "init_prompt.md"
            self.assertTrue(init_prompt.exists())
            self.assertIn("strategies/avalon/level_5.md", init_prompt.read_text(encoding="utf-8").replace("\\", "/"))

            observation = {"type": "observation", "player": "AI-1", "action": "vote_team"}
            request_path = backend.write_request("avalon", observation, retry="bad shape")
            payload = json.loads(request_path.read_text(encoding="utf-8"))
            response_path = Path(payload["response_path"])
            response_path.parent.mkdir(parents=True, exist_ok=True)
            response_path.write_text(
                json.dumps({"decision": {"action": "approve"}, "message": "ok"}, ensure_ascii=False),
                encoding="utf-8",
            )

            response = backend.read_response(request_path)

            self.assertEqual(response["decision"]["action"], "approve")
            self.assertEqual(response["message"], "ok")

    def test_file_subagent_backend_keeps_chinese_player_prompts_separate(self):
        with tempfile.TemporaryDirectory() as td:
            session_dir = Path(td) / "codex-file"
            backend = FileSubagentBackend(session_dir=session_dir, timeout=0.01, poll_interval=0)
            players = ["张伟", "王芳", "李娜", "刘洋", "陈杰", "赵敏", "周涛", "黄磊"]

            backend.initialize_players("avalon", players, {"strategies": {p: 3 for p in players}}, session_dir)

            registry = json.loads((session_dir / "subagents" / "registry.json").read_text(encoding="utf-8"))
            prompt_paths = [Path(registry[player]["prompt_path"]) for player in players]

            self.assertEqual(len(set(prompt_paths)), len(players))
            self.assertFalse(any(path.parent.name == "player" for path in prompt_paths))
            for player, prompt_path in zip(players, prompt_paths):
                self.assertTrue(prompt_path.exists())
                self.assertIn(f"`{player}`", prompt_path.read_text(encoding="utf-8"))

    def test_cli_submit_subagent_response_writes_response_path_from_request(self):
        with tempfile.TemporaryDirectory() as td:
            session_dir = Path(td) / "codex-file"
            backend = FileSubagentBackend(session_dir=session_dir, timeout=0.01, poll_interval=0)
            request_path = backend.write_request(
                "avalon",
                {"type": "observation", "player": "AI-1", "action": "vote_team"},
            )
            payload_file = Path(td) / "payload.json"
            payload_file.write_text(
                json.dumps({"decision": {"action": "reject"}, "message": "no"}, ensure_ascii=False),
                encoding="utf-8",
            )

            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = main([
                    "submit-subagent-response",
                    "--request-file",
                    str(request_path),
                    "--response-file",
                    str(payload_file),
                ])

            request_payload = json.loads(request_path.read_text(encoding="utf-8"))
            response_path = Path(request_payload["response_path"])
            response = json.loads(response_path.read_text(encoding="utf-8"))
            self.assertEqual(code, 0)
            self.assertIn(str(response_path), stdout.getvalue())
            self.assertEqual(response["decision"]["action"], "reject")
            self.assertEqual(response["message"], "no")


if __name__ == "__main__":
    unittest.main()
