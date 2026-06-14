import unittest

from acrpg.core.types import PlayerConfig
from acrpg.server.gateway import PermissionError, PlayerGateway
from acrpg.server.sessions import SessionStore


def make_session(root):
    store = SessionStore(root)
    session = store.create_session(
        game="avalon",
        players=[PlayerConfig(id=f"P{i}", name=f"P{i}", type="mock") for i in range(1, 6)],
        config={},
        seed=123,
    )
    return store, session


class GatewayTests(unittest.TestCase):
    def test_gateway_returns_only_bound_player_view(self):
        import tempfile
        from pathlib import Path

        store, session = make_session(Path(tempfile.mkdtemp()))
        gateway = PlayerGateway(store)
        token = session.tokens["P1"]

        view = gateway.view(token)

        self.assertEqual(view.player_id, "P1")
        self.assertNotIn("player_roles", view.public)

    def test_gateway_rejects_submit_from_non_waiting_token(self):
        import tempfile
        from pathlib import Path

        store, session = make_session(Path(tempfile.mkdtemp()))
        gateway = PlayerGateway(store)
        pending = session.game.pending()
        waiting = pending.waiting_for[0]
        other = next(player.id for player in session.players if player.id != waiting)

        with self.assertRaisesRegex(PermissionError, "not waiting"):
            gateway.submit(
                session.tokens[other],
                pending.request_id,
                {"action": "nominate_team", "team": ["P1", "P2"]},
                "",
            )

    def test_gateway_persists_submit_events_and_snapshot(self):
        import tempfile
        from pathlib import Path

        root = Path(tempfile.mkdtemp())
        store, session = make_session(root)
        gateway = PlayerGateway(store)
        pending = session.game.pending()
        waiting = pending.waiting_for[0]

        result = gateway.submit(
            session.tokens[waiting],
            pending.request_id,
            {"action": "nominate_team", "team": ["P1", "P2"]},
            "team proposed",
            thoughts="I am testing a private observer thought.",
        )

        self.assertEqual(result.pending.action, "discuss")
        self.assertTrue((session.path / "events.jsonl").exists())
        self.assertTrue((session.path / "snapshot.json").exists())
        observer_log = store.read_observer_log(session)
        self.assertEqual(observer_log[0]["internal_thoughts"], "I am testing a private observer thought.")
        visible_events = gateway.events(session.tokens["P1"])
        self.assertNotIn("testing a private observer thought", str(visible_events))


if __name__ == "__main__":
    unittest.main()
