import tempfile
from pathlib import Path
import unittest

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

    def test_codex_cli_worker_reports_missing_machine_protocol(self):
        worker = CodexCliWorker(
            player_id="P1",
            token="tok_x",
            session_id="sess_x",
            root=Path(tempfile.mkdtemp()),
            command=["codex"],
        )

        with self.assertRaisesRegex(RuntimeError, "machine-stable"):
            worker.start()


if __name__ == "__main__":
    unittest.main()
