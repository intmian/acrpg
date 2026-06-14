from __future__ import annotations

import argparse
import json
from pathlib import Path

from acrpg.cli.admin import run_smoke
from acrpg.cli.player import jsonable, run_player_command


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="acrpg")
    sub = parser.add_subparsers(dest="command", required=True)
    serve = sub.add_parser("serve", help="Start the local ACRPG web server")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--session-root", type=Path, default=Path("sessions"))

    smoke = sub.add_parser("smoke", help="Run a deterministic mock AI game")
    smoke.add_argument("--session-root", type=Path, default=Path("sessions"))
    smoke.add_argument("--game", default="avalon", choices=["avalon", "texas_holdem"])
    smoke.add_argument("--seed", type=int)
    smoke.add_argument("--stop-after-start", action="store_true")
    smoke.add_argument("--players", type=int, default=5)
    smoke.add_argument("--levels", help="Comma-separated AI levels, one per player")
    smoke.add_argument("--random-levels", action="store_true")
    smoke.add_argument("--backend", default="mock", choices=["mock", "codex-cli"])
    smoke.add_argument("--model")
    smoke.add_argument("--thinking")

    player = sub.add_parser("player", help="Interact through a player token")
    player_sub = player.add_subparsers(dest="player_command", required=True)
    view = player_sub.add_parser("view", help="Show the current player view")
    _add_player_common(view)
    view.add_argument("--request-id")

    events = player_sub.add_parser("events", help="List visible events")
    _add_player_common(events)
    events.add_argument("--since", type=int, default=0)

    legal = player_sub.add_parser("legal-actions", help="List legal actions")
    _add_player_common(legal)
    legal.add_argument("--request-id", required=True)

    submit = player_sub.add_parser("submit", help="Submit a player decision")
    _add_player_common(submit)
    submit.add_argument("--request-id", required=True)
    source = submit.add_mutually_exclusive_group(required=True)
    source.add_argument("--response-file")
    source.add_argument("--response-json")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "smoke":
        levels = _parse_levels(args.levels) if args.levels else None
        payload = run_smoke(
            args.session_root,
            args.seed,
            stop_after_start=args.stop_after_start,
            player_count=args.players,
            levels=levels,
            use_random_levels=args.random_levels,
            model=args.model,
            thinking=args.thinking,
            game=args.game,
            backend=args.backend,
        )
        print(json.dumps(jsonable(payload), ensure_ascii=False, indent=2))
        return 0
    if args.command == "player":
        payload = run_player_command(args)
        print(json.dumps(jsonable(payload), ensure_ascii=False, indent=2))
        return 0
    if args.command == "serve":
        from acrpg.server.app import serve_forever

        serve_forever(args.host, args.port, args.session_root)
        return 0
    return 0


def _add_player_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--session-root", type=Path, default=Path("sessions"))
    parser.add_argument("--token", required=True)


def _parse_levels(raw: str) -> list[int]:
    return [int(part.strip()) for part in raw.split(",") if part.strip()]
