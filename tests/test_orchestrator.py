import unittest
import threading
import time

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

    def test_mock_workers_finish_texas_session(self):
        import tempfile
        from pathlib import Path

        root = Path(tempfile.mkdtemp())
        store = SessionStore(root)
        players = [PlayerConfig(id=f"P{i}", name=f"P{i}", type="mock") for i in range(1, 5)]
        orchestrator = Orchestrator(store, WorkerManager())

        summary = orchestrator.run_to_completion("texas_holdem", players, {}, seed=123, max_steps=50)

        self.assertEqual(summary["game"], "texas_holdem")
        self.assertIn(summary["winner"], {"P1", "P2", "P3", "P4"})
        self.assertIn("showdown", summary["result"]["reason"])
        self.assertGreater(len(summary["observer_log"]), 0)

    def test_parallel_pending_players_are_decided_concurrently(self):
        import tempfile
        from pathlib import Path

        class CountingWorker:
            def __init__(self, counter):
                self.counter = counter

            def decide(self, gateway, token, request_id):
                with self.counter["lock"]:
                    self.counter["active"] += 1
                    self.counter["max_active"] = max(self.counter["max_active"], self.counter["active"])
                time.sleep(0.05)
                with self.counter["lock"]:
                    self.counter["active"] -= 1
                return {"decision": {"action": "check"}, "message": "Check.", "thoughts": "parallel test"}

        class CountingWorkerManager:
            def __init__(self):
                self.counter = {"active": 0, "max_active": 0, "lock": threading.Lock()}
                self.workers = {}

            def get_worker(self, player, token=None, session_id=None):
                if player.id not in self.workers:
                    self.workers[player.id] = CountingWorker(self.counter)
                return self.workers[player.id]

            def shutdown_all(self):
                pass

        root = Path(tempfile.mkdtemp())
        store = SessionStore(root)
        players = [PlayerConfig(id=f"P{i}", name=f"P{i}", type="mock") for i in range(1, 5)]
        manager = CountingWorkerManager()
        orchestrator = Orchestrator(store, manager)

        orchestrator.run_to_completion("texas_holdem", players, {}, seed=123, max_steps=10)

        self.assertGreater(manager.counter["max_active"], 1)


if __name__ == "__main__":
    unittest.main()
