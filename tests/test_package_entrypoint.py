import unittest


class PackageEntrypointTests(unittest.TestCase):
    def test_cli_parser_exposes_new_commands(self):
        from acrpg.cli.main import build_parser

        parser = build_parser()
        commands = parser._subparsers._group_actions[0].choices
        self.assertTrue({"serve", "smoke", "player"}.issubset(commands))


if __name__ == "__main__":
    unittest.main()
