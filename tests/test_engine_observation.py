import unittest

from engine.games.avalon import Game as AvalonGame
from engine.games.texas_holdem import Game as TexasGame


class EngineObservationTests(unittest.TestCase):
    def test_avalon_is_human_uses_shared_config_key(self):
        game = AvalonGame()
        resp = game.init(["A", "B", "C", "D", "E"], {"is_human": {"A": True}})

        self.assertEqual(resp["type"], "init_result")
        self.assertEqual([info["player"] for info in resp["human_infos"]], ["A"])

    def test_avalon_pending_status_and_observe_after_init(self):
        game = AvalonGame()
        resp = game.init(["A", "B", "C", "D", "E"], {"is_human": {"A": True}})
        captain = resp["next"]["player"]

        pending = game.query("pending_status")
        self.assertEqual(pending["type"], "info")
        self.assertEqual(pending["data"]["pending_action"], "nominate_team")
        self.assertEqual(pending["data"]["waiting_for"], [captain])
        self.assertFalse(pending["data"]["parallel"])

        obs = game.query("observe", player=captain)
        self.assertEqual(obs["type"], "observation")
        self.assertEqual(obs["player"], captain)
        self.assertEqual(obs["action"], "nominate_team")
        self.assertIn("public", obs)
        self.assertIn("private", obs)
        self.assertEqual(obs["legal"][0]["action"], "nominate_team")

    def test_avalon_restore_preserves_pending_observation(self):
        original = AvalonGame()
        resp = original.init(["A", "B", "C", "D", "E"], {})
        captain = resp["next"]["player"]
        dumped = original.dump()

        restored = AvalonGame()
        restored.load(dumped)

        pending = restored.query("pending_status")
        self.assertEqual(pending["data"]["waiting_for"], [captain])

        obs = restored.query("observe", player=captain)
        self.assertEqual(obs["type"], "observation")
        self.assertEqual(obs["player"], captain)
        self.assertEqual(obs["action"], "nominate_team")

    def test_avalon_red_score_win_reveals_roles(self):
        game = AvalonGame()
        game.init(["A", "B", "C", "D", "E"], {})
        game.score = {"blue": 0, "red": 2}
        game.round = 3
        game.current_team = ["A", "B"]
        game._pending_action = "quest_card"
        game._pending_players = ["A", "B"]
        game._pending_decisions = {
            "A": {"action": "fail"},
            "B": {"action": "success"},
        }

        result = game._process_quest(game._pending_decisions)

        self.assertEqual(result["type"], "transition")
        self.assertEqual(result["next"]["type"], "game_over")
        self.assertEqual(result["next"]["winner"], "red")
        self.assertEqual(set(result["next"]["result"]["roles"]), set(game.players))
        self.assertEqual(result["next"]["result"]["score"], {"blue": 0, "red": 3})

    def test_avalon_assassination_result_includes_replay_history(self):
        game = AvalonGame()
        game.init(["A", "B", "C", "D", "E"], {})
        game.player_roles = {
            "A": "merlin",
            "B": "percival",
            "C": "loyal_servant",
            "D": "morgana",
            "E": "assassin",
        }
        game.player_sides = {
            "A": "blue",
            "B": "blue",
            "C": "blue",
            "D": "red",
            "E": "red",
        }
        game.score = {"blue": 3, "red": 2}
        game.quest_history = [{"round": 1, "team": ["A", "B"], "success": True, "fail_count": 0}]
        game.vote_history = [{"round": 1, "attempt": 1, "team": ["A", "B"], "votes": {"A": "approve"}}]

        result = game._process_assassination(
            {"E": {"action": "assassinate", "target": "A"}},
            ["E"],
        )

        self.assertEqual(result["type"], "game_over")
        self.assertEqual(result["winner"], "red")
        self.assertEqual(result["result"]["quest_history"], game.quest_history)
        self.assertEqual(result["result"]["vote_history"], game.vote_history)
        self.assertEqual(set(result["result"]["roles"]), set(game.players))

    def test_texas_pending_status_and_observe_after_init(self):
        game = TexasGame()
        resp = game.init(["A", "B"], {"is_human": {"A": True}, "total_hands": 1})
        actor = resp["next"]["player"]

        pending = game.query("pending_status")
        self.assertEqual(pending["type"], "info")
        self.assertEqual(pending["data"]["pending_action"], "betting")
        self.assertEqual(pending["data"]["waiting_for"], [actor])
        self.assertFalse(pending["data"]["parallel"])

        obs = game.query("observe", player=actor)
        self.assertEqual(obs["type"], "observation")
        self.assertEqual(obs["player"], actor)
        self.assertEqual(obs["action"], "betting")
        self.assertIn("hole_cards", obs["private"])
        self.assertGreaterEqual(len(obs["legal"]), 1)


if __name__ == "__main__":
    unittest.main()
