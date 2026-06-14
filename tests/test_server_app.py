import json
import time
import unittest
from urllib.error import HTTPError
from urllib.request import urlopen

from acrpg.server.app import create_app_server
from acrpg.core.types import PlayerConfig
from acrpg.server.sessions import SessionStore


class ServerAppTests(unittest.TestCase):
    def test_app_server_serves_index_and_smoke_api(self):
        import tempfile
        from pathlib import Path

        server = create_app_server("127.0.0.1", 0, Path(tempfile.mkdtemp()))
        server.start()
        try:
            base = f"http://127.0.0.1:{server.port}"
            html = urlopen(base + "/", timeout=5).read().decode("utf-8")
            self.assertIn("ACRPG", html)
            self.assertIn("data-testid=\"command-center\"", html)
            self.assertIn("data-testid=\"level-grid\"", html)
            self.assertIn("data-testid=\"module-switcher\"", html)
            self.assertIn("data-testid=\"observer-feed\"", html)
            self.assertIn("本地 AI 桌游竞技场", html)
            self.assertNotIn("backend-mode", html)
            self.assertNotIn("Mock", html)

            payload = urlopen(
                base + "/api/smoke?seed=123&players=6&levels=1,2,3,4,5,2"
                "&names=%E5%94%90%E4%B8%89%E8%97%8F|%E5%AD%99%E6%82%9F%E7%A9%BA|%E7%8C%AA%E5%85%AB%E6%88%92|%E6%B2%99%E6%82%9F%E5%87%80|%E7%99%BD%E9%BE%99%E9%A9%AC|%E8%A7%82%E9%9F%B3%E4%BD%BF%E8%80%85"
                "&chaos=1,3,4,1,2,1&talk=3,5,5,2,2,3&fallibility=2,2,4,2,2,1"
                "&styles=%E8%B0%A8%E6%85%8E|%E9%94%8B%E5%88%A9|%E5%98%B4%E7%A2%8E|%E6%B2%89%E7%A8%B3|%E5%86%B7%E9%9D%99|%E6%B8%A9%E5%92%8C"
                "&personas=%E8%AE%B2%E5%8E%9F%E5%88%99|%E7%88%B1%E7%82%B9%E7%A0%B4|%E7%88%B1%E5%90%90%E6%A7%BD|%E9%87%8D%E8%A7%86%E8%AE%B0%E5%BD%95|%E5%86%B7%E9%9D%99%E6%97%81%E8%A7%82|%E6%B8%A9%E5%92%8C%E6%8E%A8%E8%BF%9B"
                "&model=gpt-5.5&thinking=medium&theme=%E8%A5%BF%E6%B8%B8%E4%BA%BA%E7%89%A9%E8%B0%B1"
                "&setting=%E5%8F%AA%E4%BD%BF%E7%94%A8%E4%BA%BA%E7%89%A9%E6%B0%94%E8%B4%A8",
                timeout=10,
            ).read()
            summary = json.loads(payload)
            self.assertIn(summary["winner"], {"blue", "red"})
            self.assertEqual([player["strategy"] for player in summary["players"]], [1, 2, 3, 4, 5, 2])
            self.assertEqual(summary["players"][0]["name"], "唐三藏")
            self.assertEqual(summary["players"][1]["chaos"], 3)
            self.assertEqual(summary["players"][2]["talkativeness"], 5)
            self.assertEqual(summary["players"][3]["style"], "沉稳")
            self.assertEqual(summary["config"]["admin_ai"]["model"], "gpt-5.5")
            self.assertEqual(summary["config"]["admin_ai"]["thinking"], "medium")
            self.assertEqual(summary["config"]["theme"], "西游人物谱")
            self.assertEqual(summary["config"]["setting"], "只使用人物气质")
            self.assertIn("observer_log", summary)

            with self.assertRaises(HTTPError) as error:
                urlopen(base + "/api/smoke?backend=invalid", timeout=5).read()
            self.assertEqual(error.exception.code, 400)
            error_payload = json.loads(error.exception.read())
            self.assertEqual(error_payload["code"], "invalid_backend")
            self.assertEqual(error_payload["error"], "backend must be script-ai or codex-cli")
        finally:
            server.stop()

    def test_app_server_serves_live_run_status(self):
        import tempfile
        from pathlib import Path

        root = Path(tempfile.mkdtemp())
        store = SessionStore(root)
        players = [PlayerConfig(id=f"P{i}", name=f"P{i}", type="script-ai") for i in range(1, 6)]
        session = store.create_session(
            "avalon",
            players,
            {"run_id": "run_test", "theme": "西游人物谱", "setting": "只使用人物气质"},
            seed=123,
        )
        server = create_app_server("127.0.0.1", 0, root)
        server.start()
        try:
            base = f"http://127.0.0.1:{server.port}"
            payload = urlopen(base + "/api/runs/run_test", timeout=5).read()
            status = json.loads(payload)

            self.assertEqual(status["run_id"], "run_test")
            self.assertEqual(status["session_id"], session.id)
            self.assertEqual(status["status"], "running")
            self.assertEqual(status["config"]["theme"], "西游人物谱")
            self.assertGreaterEqual(len(status["events"]), 1)
            self.assertIn("pending", status)
            self.assertEqual(status["players"][0]["name"], "P1")
            self.assertEqual(status["public_state"]["theme"], "西游人物谱")
            self.assertEqual(status["public_state"]["setting"], "只使用人物气质")
        finally:
            server.stop()

    def test_app_server_starts_run_in_background(self):
        import tempfile
        from pathlib import Path

        root = Path(tempfile.mkdtemp())
        server = create_app_server("127.0.0.1", 0, root)
        server.start()
        try:
            base = f"http://127.0.0.1:{server.port}"
            start_payload = json.loads(
                urlopen(
                    base + "/api/run/start?run_id=run_async&seed=123&players=5&levels=1,2,3,4,5"
                    "&backend=script-ai&theme=%E4%B8%89%E5%9B%BD%E4%BA%BA%E7%89%A9%E8%B0%B1"
                    "&setting=%E5%8F%AA%E5%8F%96%E4%BA%BA%E7%89%A9%E6%80%A7%E6%A0%BC"
                    "&names=%E8%AF%B8%E8%91%9B%E4%BA%AE|%E5%91%A8%E7%91%9C|%E9%B2%81%E8%82%83|%E6%9B%B9%E6%93%8D|%E5%BA%9E%E7%BB%9F"
                    "&chaos=1,2,1,3,2&talk=4,4,3,4,3&fallibility=1,2,2,2,2",
                    timeout=5,
                ).read()
            )
            self.assertEqual(start_payload["status"], "started")

            status = None
            for _ in range(30):
                status = json.loads(urlopen(base + "/api/runs/run_async", timeout=5).read())
                if status["status"] == "complete":
                    break
                time.sleep(0.1)

            self.assertIsNotNone(status)
            self.assertEqual(status["status"], "complete")
            self.assertIn(status["summary"]["winner"], {"blue", "red"})
            self.assertEqual(status["players"][0]["name"], "诸葛亮")
            self.assertEqual(status["public_state"]["theme"], "三国人物谱")
            self.assertEqual(status["public_state"]["setting"], "只取人物性格")
        finally:
            server.stop()


if __name__ == "__main__":
    unittest.main()
