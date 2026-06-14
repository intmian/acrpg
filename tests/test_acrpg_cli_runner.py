import json
import tempfile
import unittest
from pathlib import Path

from acrpg.runner import PureAIRunner, validate_bot_response
from acrpg.session import create_session_config


class AcrpgCliRunnerTests(unittest.TestCase):
    def test_create_session_config_writes_players_and_config(self):
        with tempfile.TemporaryDirectory() as td:
            session_dir = Path(td) / "session"

            create_session_config(
                session_dir=session_dir,
                players=["A", "B", "C"],
                config={"is_human": {}, "strategies": {"A": 3}},
            )

            self.assertEqual(
                json.loads((session_dir / "players.json").read_text(encoding="utf-8")),
                ["A", "B", "C"],
            )
            self.assertEqual(
                json.loads((session_dir / "config.json").read_text(encoding="utf-8")),
                {"is_human": {}, "strategies": {"A": 3}},
            )

    def test_validate_bot_response_rejects_bad_shapes(self):
        self.assertEqual(
            validate_bot_response({"decision": {"action": "approve"}, "message": "ok"}),
            {"decision": {"action": "approve"}, "message": "ok"},
        )

        with self.assertRaises(ValueError):
            validate_bot_response("not json")
        with self.assertRaises(ValueError):
            validate_bot_response({"message": "missing decision"})
        with self.assertRaises(ValueError):
            validate_bot_response({"decision": "approve"})
        with self.assertRaises(ValueError):
            validate_bot_response({"decision": {"action": "approve"}, "message": 123})

    def test_pure_ai_runner_exports_summary_and_replay(self):
        with tempfile.TemporaryDirectory() as td:
            session_dir = Path(td) / "avalon-six-ai"
            players = ["AI-1", "AI-2", "AI-3", "AI-4", "AI-5", "AI-6"]
            runner = PureAIRunner(
                game_name="avalon",
                players=players,
                config={"is_human": {}, "strategies": {p: 3 for p in players}},
                session_dir=session_dir,
                seed=20260612,
            )

            summary = runner.run()

            self.assertIn(summary["winner"], {"blue", "red"})
            self.assertEqual(summary["game"], "avalon")
            self.assertEqual(summary["players"], players)
            self.assertGreater(summary["decision_count"], 0)
            self.assertTrue((session_dir / "game_summary.json").exists())
            self.assertTrue((session_dir / "replay.json").exists())
            self.assertTrue((session_dir / "events.jsonl").exists())
            self.assertTrue(any((session_dir / "observations").glob("*.json")))
            self.assertTrue(any((session_dir / "decisions").glob("*.json")))

            replay = json.loads((session_dir / "replay.json").read_text(encoding="utf-8"))
            self.assertEqual(replay["summary"]["winner"], summary["winner"])
            self.assertGreater(len(replay["events"]), 0)


if __name__ == "__main__":
    unittest.main()
