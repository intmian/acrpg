import contextlib
import io
import json
import tempfile
import tomllib
import unittest
from pathlib import Path

from acrpg.cli import choose_backend_name, main
from acrpg.session import write_json


class AcrpgAdminCliTests(unittest.TestCase):
    def test_pending_lists_only_unanswered_subagent_requests(self):
        with tempfile.TemporaryDirectory() as td:
            session_dir = Path(td)
            write_json(session_dir / "subagents" / "registry.json", {
                "AI-1": {"prompt_path": str(session_dir / "subagents" / "AI-1" / "init_prompt.md")}
            })
            open_request = session_dir / "subagent_requests" / "0001_AI-1.json"
            done_request = session_dir / "subagent_requests" / "0002_AI-1.json"
            open_response = session_dir / "subagent_responses" / "0001_AI-1.json"
            done_response = session_dir / "subagent_responses" / "0002_AI-1.json"
            write_json(open_request, {
                "game": "avalon",
                "player": "AI-1",
                "action": "vote_team",
                "retry": None,
                "response_path": str(open_response),
            })
            write_json(done_request, {
                "game": "avalon",
                "player": "AI-1",
                "action": "discuss",
                "retry": "bad json",
                "response_path": str(done_response),
            })
            write_json(done_response, {"decision": {"action": "speak"}, "message": "ok"})

            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = main(["pending", "--session-dir", str(session_dir), "--json"])

            pending = json.loads(stdout.getvalue())
            self.assertEqual(code, 0)
            self.assertEqual(len(pending), 1)
            self.assertEqual(pending[0]["player"], "AI-1")
            self.assertEqual(pending[0]["action"], "vote_team")
            self.assertEqual(Path(pending[0]["request_path"]), open_request)
            self.assertEqual(Path(pending[0]["response_path"]), open_response)
            self.assertTrue(pending[0]["init_prompt_path"].endswith("init_prompt.md"))

    def test_summarize_outputs_human_readable_avalon_report(self):
        with tempfile.TemporaryDirectory() as td:
            session_dir = Path(td)
            write_json(session_dir / "game_summary.json", {
                "game": "avalon",
                "winner": "blue",
                "score": {"blue": 3, "red": 1},
                "players": ["A", "B"],
                "roles": {"A": "梅林", "B": "刺客"},
                "quest_history": [
                    {"round": 1, "team": ["A", "B"], "success": False, "fail_count": 1},
                    {"round": 2, "team": ["A"], "success": True, "fail_count": 0},
                ],
                "decision_count": 12,
                "observation_count": 12,
            })

            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = main(["summarize", "--session-dir", str(session_dir)])

            text = stdout.getvalue()
            self.assertEqual(code, 0)
            self.assertIn("游戏: avalon", text)
            self.assertIn("胜者: blue", text)
            self.assertIn("第1轮: 失败", text)
            self.assertIn("A=梅林", text)

    def test_game_info_exposes_mod_contract_as_json(self):
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = main(["game-info", "--game", "avalon", "--json"])

        info = json.loads(stdout.getvalue())
        self.assertEqual(code, 0)
        self.assertEqual(info["name"], "avalon")
        self.assertEqual(info["player_count"], {"min": 5, "max": 10})
        self.assertIn("engine/games/avalon.py", info["engine_module"].replace("\\", "/"))
        self.assertIn("阿瓦隆/rules.md", [p.replace("\\", "/") for p in info["resources"]])
        self.assertIn("strategies/avalon", info["strategy_dir"].replace("\\", "/"))
        self.assertEqual(info["required_queries"], ["pending_status", "observe"])

    def test_pyproject_installs_acrpg_console_script(self):
        data = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))

        self.assertEqual(data["project"]["name"], "acrpg")
        self.assertEqual(data["project"]["scripts"]["acrpg"], "acrpg.cli:main")

    def test_run_backend_defaults_to_real_codex_file_not_script_ai(self):
        self.assertEqual(choose_backend_name(backend=None, pure_ai=False, script_ai=False), "codex-file")
        self.assertEqual(choose_backend_name(backend=None, pure_ai=False, script_ai=True), "mock")
        self.assertEqual(choose_backend_name(backend=None, pure_ai=True, script_ai=False), "mock")
        self.assertEqual(choose_backend_name(backend="mock", pure_ai=False, script_ai=False), "mock")

        with self.assertRaises(ValueError):
            choose_backend_name(backend="codex-file", pure_ai=False, script_ai=True)


if __name__ == "__main__":
    unittest.main()
