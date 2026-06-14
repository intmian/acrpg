import json
import unittest
from urllib.request import urlopen

from acrpg.server.app import create_app_server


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
            self.assertIn("data-testid=\"backend-mode\"", html)
            self.assertIn("data-testid=\"observer-feed\"", html)
            self.assertIn("Avalon Control Room", html)

            payload = urlopen(
                base + "/api/smoke?seed=123&players=6&levels=1,2,3,4,5,2&model=gpt-5.5&thinking=xhigh",
                timeout=10,
            ).read()
            summary = json.loads(payload)
            self.assertIn(summary["winner"], {"blue", "red"})
            self.assertEqual([player["strategy"] for player in summary["players"]], [1, 2, 3, 4, 5, 2])
            self.assertEqual(summary["config"]["admin_ai"]["model"], "gpt-5.5")
            self.assertEqual(summary["config"]["admin_ai"]["thinking"], "xhigh")
            self.assertIn("observer_log", summary)
        finally:
            server.stop()


if __name__ == "__main__":
    unittest.main()
