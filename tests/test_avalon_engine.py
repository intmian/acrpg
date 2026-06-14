import unittest

from acrpg.core.types import PlayerConfig
from acrpg.games.avalon.game import AvalonGame


def players(count: int = 5) -> list[PlayerConfig]:
    return [PlayerConfig(id=f"P{i}", name=f"P{i}", type="mock") for i in range(1, count + 1)]


class AvalonEngineTests(unittest.TestCase):
    def test_avalon_start_creates_pending_leader_request(self):
        game = AvalonGame(seed=123)
        result = game.start(players(), {})
        pending = game.pending()

        self.assertTrue(result.events)
        self.assertEqual(pending.action, "nominate_team")
        self.assertEqual(len(pending.waiting_for), 1)

        view = game.view_for(pending.waiting_for[0], pending.request_id)
        self.assertTrue(view.private["role_key"])
        self.assertEqual(view.public["phase"], "team_building")
        self.assertEqual(view.legal_actions[0]["action"], "nominate_team")

    def test_avalon_rejects_private_leak_between_players(self):
        game = AvalonGame(seed=123)
        game.start(players(), {})
        p1 = game.players[0].id

        view = game.view_for(p1)

        self.assertEqual(set(view.private), {"role_key", "role", "side", "knowledge"})
        self.assertNotIn("player_roles", view.public)

    def test_avalon_snapshot_restore_preserves_pending_request(self):
        game = AvalonGame(seed=123)
        game.start(players(), {})
        request_id = game.pending().request_id

        restored = AvalonGame.restore(game.snapshot())

        self.assertEqual(restored.pending().request_id, request_id)


if __name__ == "__main__":
    unittest.main()
