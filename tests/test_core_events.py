from pathlib import Path
import unittest

from acrpg.core.events import append_event, read_events
from acrpg.core.ids import new_session_id, new_token
from acrpg.core.snapshots import read_snapshot, write_snapshot
from acrpg.core.types import Event


class CoreEventsTests(unittest.TestCase):
    def test_event_jsonl_round_trip(self):
        with self.subTest("event jsonl"):
            temp = self._temp_path("events.jsonl")
            event = Event(seq=1, type="session_started", data={"game": "avalon"})
            append_event(temp, event)
            self.assertEqual(read_events(temp), [event])

    def test_snapshot_round_trip(self):
        temp = self._temp_path("snapshot.json")
        write_snapshot(temp, {"phase": "team_building"})
        self.assertEqual(read_snapshot(temp), {"phase": "team_building"})

    def test_ids_are_prefixed_and_distinct(self):
        self.assertTrue(new_session_id().startswith("sess_"))
        self.assertTrue(new_token("sess_a", "P1").startswith("tok_"))
        self.assertNotEqual(new_token("sess_a", "P1"), new_token("sess_a", "P1"))

    def _temp_path(self, name: str) -> Path:
        import tempfile

        root = Path(tempfile.mkdtemp())
        return root / name


if __name__ == "__main__":
    unittest.main()
