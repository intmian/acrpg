"""Command-line interface for ACRPG."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from acrpg.admin import list_pending_requests, render_summary
from acrpg.game_mods import get_game_info
from acrpg.mock_ai import MockAIBackend
from acrpg.registry import list_games
from acrpg.runner import PureAIRunner, validate_bot_response
from acrpg.session import create_session_config, default_session_dir, read_json, write_json
from acrpg.subagents import FileSubagentBackend


def _default_config(players: list[str]) -> dict:
    return {
        "is_human": {},
        "strategies": {player: 3 for player in players},
        "chaos_values": {player: 1 for player in players},
        "styles": {},
    }


def choose_backend_name(backend: str | None, pure_ai: bool = False, script_ai: bool = False) -> str:
    if (pure_ai or script_ai) and backend and backend != "mock":
        raise ValueError("--pure-ai/--script-ai are aliases for --backend mock")
    if pure_ai or script_ai:
        return "mock"
    return backend or "codex-file"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="acrpg", description="ACRPG board-game CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list-games", help="List available game modules")

    init = sub.add_parser("init-config", help="Create players.json and config.json")
    init.add_argument("--game", required=True)
    init.add_argument("--players", nargs="+", required=True)
    init.add_argument("--session-dir", type=Path, required=True)

    run = sub.add_parser("run", help="Run a game session")
    run.add_argument("--game", required=True)
    run.add_argument("--players", nargs="*")
    run.add_argument("--config-file", type=Path)
    run.add_argument("--session-dir", type=Path)
    run.add_argument("--script-ai", action="store_true", help="Use deterministic script bots for tests/smoke runs")
    run.add_argument("--pure-ai", action="store_true", help="Deprecated test-only alias for --script-ai")
    run.add_argument("--backend", choices=["mock", "codex-file"], help="Bot backend; defaults to codex-file")
    run.add_argument("--seed", type=int)
    run.add_argument("--summary-file", type=Path)
    run.add_argument("--max-retries", type=int, default=2)
    run.add_argument("--subagent-timeout", type=float, default=300)
    run.add_argument("--subagent-poll-interval", type=float, default=1)

    submit = sub.add_parser("submit-subagent-response", help="Write a Codex subagent response for a request file")
    submit.add_argument("--request-file", type=Path, required=True)
    response_input = submit.add_mutually_exclusive_group(required=True)
    response_input.add_argument("--response-file", type=Path)
    response_input.add_argument("--response-json")

    pending = sub.add_parser("pending", help="List unanswered Codex subagent requests")
    pending.add_argument("--session-dir", type=Path, required=True)
    pending.add_argument("--json", action="store_true")

    summarize = sub.add_parser("summarize", help="Render a session summary")
    summarize.add_argument("--session-dir", type=Path, required=True)
    summarize.add_argument("--json", action="store_true")

    game_info = sub.add_parser("game-info", help="Show game mod metadata")
    game_info.add_argument("--game", required=True)
    game_info.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.cmd == "list-games":
        for game in list_games():
            print(game)
        return 0

    if args.cmd == "init-config":
        config = _default_config(args.players)
        create_session_config(args.session_dir, args.players, config)
        print(args.session_dir)
        return 0

    if args.cmd == "run":
        session_dir = args.session_dir or default_session_dir(args.game)
        try:
            backend_name = choose_backend_name(args.backend, pure_ai=args.pure_ai, script_ai=args.script_ai)
        except ValueError as exc:
            parser.error(str(exc))

        if args.players:
            players = list(args.players)
        else:
            players_path = session_dir / "players.json"
            if not players_path.exists():
                parser.error("--players is required unless session-dir has players.json")
            players = read_json(players_path)

        if args.config_file:
            config = read_json(args.config_file)
        elif (session_dir / "config.json").exists():
            config = read_json(session_dir / "config.json")
        else:
            config = _default_config(players)

        if backend_name == "mock":
            backend = MockAIBackend()
        elif backend_name == "codex-file":
            backend = FileSubagentBackend(
                session_dir=session_dir,
                timeout=args.subagent_timeout,
                poll_interval=args.subagent_poll_interval,
            )
        else:
            parser.error(f"unknown backend: {backend_name}")

        runner = PureAIRunner(
            game_name=args.game,
            players=players,
            config=config,
            session_dir=session_dir,
            seed=args.seed,
            backend=backend,
            max_retries=args.max_retries,
        )
        summary = runner.run()
        if args.summary_file:
            write_json(args.summary_file, summary)
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "submit-subagent-response":
        request = read_json(args.request_file)
        response_path = Path(request["response_path"])
        if args.response_file:
            response = read_json(args.response_file)
        else:
            response = json.loads(args.response_json)
        response = validate_bot_response(response)
        write_json(response_path, response)
        print(response_path)
        return 0

    if args.cmd == "pending":
        pending = list_pending_requests(args.session_dir)
        if args.json:
            print(json.dumps(pending, ensure_ascii=False, indent=2))
        else:
            if not pending:
                print("No pending subagent requests.")
            for item in pending:
                retry = " retry" if item.get("retry") else ""
                print(f"{item['player']} {item['action']}{retry}: {item['request_path']}")
        return 0

    if args.cmd == "summarize":
        if args.json:
            print(json.dumps(read_json(args.session_dir / "game_summary.json"), ensure_ascii=False, indent=2))
        else:
            print(render_summary(args.session_dir))
        return 0

    if args.cmd == "game-info":
        info = get_game_info(args.game).to_dict()
        if args.json:
            print(json.dumps(info, ensure_ascii=False, indent=2))
        else:
            print(f"{info['name']}: {info['player_count']['min']}-{info['player_count']['max']} players")
            print(f"engine: {info['engine_module']}")
            print(f"strategy: {info['strategy_dir']}")
        return 0

    parser.error(f"unknown command: {args.cmd}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
