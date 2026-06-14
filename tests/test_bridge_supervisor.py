import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import bridge


class BridgeSupervisorTests(unittest.TestCase):
    def test_find_latest_snapshot_uses_newest_matching_game_snapshot(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            old_path = root / "snapshot_avalon_20260612_100000.json"
            new_path = root / "snapshot_avalon_20260612_110000.json"
            other_path = root / "snapshot_texas_holdem_20260612_120000.json"
            old_path.write_text(json.dumps({"game": "avalon"}), encoding="utf-8")
            new_path.write_text(json.dumps({"game": "avalon"}), encoding="utf-8")
            other_path.write_text(json.dumps({"game": "texas_holdem"}), encoding="utf-8")
            os.utime(old_path, (1, 1))
            os.utime(new_path, (2, 2))
            os.utime(other_path, (3, 3))

            self.assertEqual(bridge._find_latest_snapshot("avalon", root), str(new_path))

    def test_write_recovered_pending_tasks_writes_single_observation(self):
        with tempfile.TemporaryDirectory() as td:
            task_dir = Path(td)
            pending = {"waiting_for": ["Alice"]}
            observations = {
                "Alice": {
                    "type": "observation",
                    "player": "Alice",
                    "action": "vote_team",
                    "public": {},
                    "private": {},
                    "legal": [{"action": "approve"}],
                    "message": "vote",
                }
            }

            bridge._write_recovered_pending_tasks(str(task_dir), pending, observations)

            data = json.loads((task_dir / bridge.FILE_TASK).read_text(encoding="utf-8"))
            self.assertEqual(data["type"], "action_request")
            self.assertEqual(data["player"], "Alice")

    def test_write_recovered_pending_tasks_writes_parallel_observations(self):
        with tempfile.TemporaryDirectory() as td:
            task_dir = Path(td)
            pending = {"waiting_for": ["Alice", "Bob"]}
            observations = {
                name: {
                    "type": "observation",
                    "player": name,
                    "action": "vote_team",
                    "public": {},
                    "private": {},
                    "legal": [{"action": "approve"}],
                    "message": "vote",
                }
                for name in pending["waiting_for"]
            }

            bridge._write_recovered_pending_tasks(str(task_dir), pending, observations)

            data = json.loads((task_dir / bridge.FILE_TASKS).read_text(encoding="utf-8"))
            self.assertEqual([item["player"] for item in data], ["Alice", "Bob"])
            self.assertTrue(all(item["type"] == "action_request" for item in data))

    def test_recover_engine_restarts_and_writes_pending_observation(self):
        with tempfile.TemporaryDirectory() as td:
            task_dir = Path(td)
            snapshot = task_dir / "snapshot_avalon_20260612_120000.json"
            snapshot.write_text(json.dumps({"game": "avalon"}), encoding="utf-8")
            proc = object()
            pending_resp = {
                "type": "info",
                "data": {
                    "pending_action": "vote_team",
                    "waiting_for": ["Alice"],
                    "collected": [],
                    "parallel": False,
                },
            }
            observation = {
                "type": "observation",
                "player": "Alice",
                "action": "vote_team",
                "public": {},
                "private": {},
                "legal": [{"action": "approve"}, {"action": "reject"}],
                "message": "vote",
            }

            with patch.object(bridge, "_find_latest_snapshot", return_value=str(snapshot)), \
                    patch.object(bridge, "_start_engine", return_value=proc) as start_engine, \
                    patch.object(bridge, "_recv", return_value={"type": "ready"}), \
                    patch.object(bridge, "_query_engine", side_effect=[pending_resp, observation]):
                recovered = bridge._recover_engine("avalon", str(task_dir))

            self.assertIsNotNone(recovered)
            self.assertIs(recovered[0], proc)
            start_engine.assert_called_once_with("avalon", str(snapshot))
            task = json.loads((task_dir / bridge.FILE_TASK).read_text(encoding="utf-8"))
            self.assertEqual(task["type"], "action_request")
            self.assertEqual(task["player"], "Alice")
            self.assertEqual(task["action"], "vote_team")

    def test_write_task_and_tasks_are_mutually_exclusive(self):
        with tempfile.TemporaryDirectory() as td:
            task_dir = Path(td)
            single = {
                "type": "action_request",
                "player": "Alice",
                "action": "nominate_team",
                "public": {},
                "private": {},
                "legal": [],
                "message": "",
            }
            parallel = [
                {
                    "type": "action_request",
                    "player": "Alice",
                    "action": "vote_team",
                    "public": {},
                    "private": {},
                    "legal": [],
                    "message": "",
                },
                {
                    "type": "action_request",
                    "player": "Bob",
                    "action": "vote_team",
                    "public": {},
                    "private": {},
                    "legal": [],
                    "message": "",
                },
            ]

            bridge._write_task(str(task_dir), single)
            self.assertTrue((task_dir / bridge.FILE_TASK).exists())
            bridge._write_tasks(str(task_dir), parallel)
            self.assertFalse((task_dir / bridge.FILE_TASK).exists())
            self.assertTrue((task_dir / bridge.FILE_TASKS).exists())

            bridge._write_task(str(task_dir), single)
            self.assertTrue((task_dir / bridge.FILE_TASK).exists())
            self.assertFalse((task_dir / bridge.FILE_TASKS).exists())

    def test_default_decision_builds_legal_avalon_nomination(self):
        decision = bridge._default_decision([
            {"action": "nominate_team", "size": 2, "players": ["A", "B", "C"]}
        ])

        self.assertEqual(decision, {"action": "nominate_team", "team": ["A", "B"]})

    def test_read_file_accepts_utf8_bom(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / bridge.FILE_DECISION
            payload = {
                "decision": {"action": "nominate_team", "team": ["C", "A"]},
                "message": "ok",
            }
            path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8-sig")

            self.assertEqual(bridge._read_file(td, bridge.FILE_DECISION), payload)

    def test_handle_error_clears_stale_task_files(self):
        with tempfile.TemporaryDirectory() as td:
            task_dir = Path(td)
            (task_dir / bridge.FILE_TASK).write_text("{}", encoding="utf-8")
            (task_dir / bridge.FILE_TASKS).write_text("[]", encoding="utf-8")

            should_exit = bridge._handle_error(str(task_dir), {"type": "error", "message": "boom"})

            self.assertTrue(should_exit)
            self.assertFalse((task_dir / bridge.FILE_TASK).exists())
            self.assertFalse((task_dir / bridge.FILE_TASKS).exists())
            self.assertTrue((task_dir / bridge.FILE_ERROR).exists())

    def test_handle_game_over_clears_stale_task_files(self):
        with tempfile.TemporaryDirectory() as td:
            task_dir = Path(td)
            (task_dir / bridge.FILE_TASK).write_text("{}", encoding="utf-8")
            (task_dir / bridge.FILE_TASKS).write_text("[]", encoding="utf-8")

            should_exit = bridge._handle_game_over(
                str(task_dir),
                {"type": "game_over", "winner": "blue", "result": {}},
            )

            self.assertTrue(should_exit)
            self.assertFalse((task_dir / bridge.FILE_TASK).exists())
            self.assertFalse((task_dir / bridge.FILE_TASKS).exists())
            self.assertTrue((task_dir / bridge.FILE_BROADCAST).exists())

    def test_parse_args_accepts_players_and_config_files(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            players_file = root / "players.json"
            config_file = root / "config.json"
            players_file.write_text(json.dumps(["A", "B"]), encoding="utf-8")
            config_file.write_text(json.dumps({"is_human": {"A": True}}), encoding="utf-8")

            argv = [
                "bridge.py",
                "--game", "avalon",
                "--players-file", str(players_file),
                "--config-file", str(config_file),
            ]
            with patch("sys.argv", argv):
                cfg = bridge.parse_args()

            self.assertEqual(cfg["players"], ["A", "B"])
            self.assertEqual(cfg["config"], {"is_human": {"A": True}})


if __name__ == "__main__":
    unittest.main()
