import unittest

from acrpg.core.types import PlayerConfig
from acrpg.server.orchestrator import Orchestrator
from acrpg.server.sessions import SessionStore
from acrpg.workers.manager import WorkerManager


class OrchestratorTests(unittest.TestCase):
    def test_mock_workers_finish_avalon_session(self):
        import tempfile
        from pathlib import Path

        root = Path(tempfile.mkdtemp())
        store = SessionStore(root)
        players = [PlayerConfig(id=f"P{i}", name=f"P{i}", type="mock") for i in range(1, 6)]
        orchestrator = Orchestrator(store, WorkerManager())

        summary = orchestrator.run_to_completion("avalon", players, {}, seed=123, max_steps=300)

        self.assertIn(summary["winner"], {"blue", "red"})
        self.assertGreater(summary["decision_count"], 0)
        self.assertIn("observer_log", summary)
        self.assertGreater(len(summary["observer_log"]), 0)
        self.assertIn("internal_thoughts", summary["observer_log"][0])
        self.assertIn("public_message", summary["observer_log"][0])
        self.assertTrue((root / summary["session_id"] / "summary.json").exists())
        self.assertTrue((root / summary["session_id"] / "replay.json").exists())


if __name__ == "__main__":
    unittest.main()
