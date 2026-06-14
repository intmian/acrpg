from __future__ import annotations

import argparse


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="acrpg")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("serve", help="Start the local ACRPG web server")
    sub.add_parser("smoke", help="Run a deterministic mock AI game")

    player = sub.add_parser("player", help="Interact through a player token")
    player_sub = player.add_subparsers(dest="player_command", required=True)
    player_sub.add_parser("view", help="Show the current player view")
    player_sub.add_parser("events", help="List visible events")
    player_sub.add_parser("legal-actions", help="List legal actions")
    player_sub.add_parser("submit", help="Submit a player decision")
    return parser


def main(argv: list[str] | None = None) -> int:
    build_parser().parse_args(argv)
    return 0

