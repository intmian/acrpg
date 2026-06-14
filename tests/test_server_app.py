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

            payload = urlopen(base + "/api/smoke?seed=123", timeout=10).read()
            summary = json.loads(payload)
            self.assertIn(summary["winner"], {"blue", "red"})
        finally:
            server.stop()


if __name__ == "__main__":
    unittest.main()
