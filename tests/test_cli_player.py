import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from acrpg.cli.main import main


def run_cli(argv: list[str]) -> tuple[int, str]:
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        code = main(argv)
    return code, buffer.getvalue()


class CliPlayerTests(unittest.TestCase):
    def test_smoke_command_writes_summary(self):
        root = Path(tempfile.mkdtemp())

        code, out = run_cli(["smoke", "--session-root", str(root), "--seed", "123"])

        self.assertEqual(code, 0)
        summary = json.loads(out)
        self.assertIn(summary["winner"], {"blue", "red"})
        self.assertGreater(summary["event_count"], 0)

    def test_texas_smoke_command_writes_summary(self):
        root = Path(tempfile.mkdtemp())

        code, out = run_cli(["smoke", "--session-root", str(root), "--game", "texas_holdem", "--players", "4", "--seed", "123"])

        self.assertEqual(code, 0)
        summary = json.loads(out)
        self.assertEqual(summary["game"], "texas_holdem")
        self.assertIn(summary["winner"], {"P1", "P2", "P3", "P4"})
        self.assertGreater(summary["event_count"], 0)
        self.assertIn("community", summary["result"])

    def test_player_view_command_outputs_bound_view(self):
        root = Path(tempfile.mkdtemp())
        code, out = run_cli(["smoke", "--session-root", str(root), "--seed", "123", "--stop-after-start"])
        self.assertEqual(code, 0)
        session_info = json.loads(out)
        waiting = session_info["pending"]["waiting_for"][0]
        token = session_info["tokens"][waiting]

        code, view_out = run_cli(["player", "view", "--session-root", str(root), "--token", token])

        self.assertEqual(code, 0)
        view = json.loads(view_out)
        self.assertEqual(view["player_id"], waiting)
        self.assertIn("role_key", view["private"])


if __name__ == "__main__":
    unittest.main()
