from __future__ import annotations

from dataclasses import asdict, is_dataclass
import json
from pathlib import Path
from typing import Any

from acrpg.server.gateway import PlayerGateway
from acrpg.server.sessions import SessionStore


def jsonable(value: Any) -> Any:
    if is_dataclass(value):
        return {key: jsonable(item) for key, item in asdict(value).items()}
    if isinstance(value, list):
        return [jsonable(item) for item in value]
    if isinstance(value, dict):
        return {key: jsonable(item) for key, item in value.items()}
    return value


def run_player_command(args) -> Any:
    gateway = PlayerGateway(SessionStore(Path(args.session_root)))
    if args.player_command == "view":
        return gateway.view(args.token, getattr(args, "request_id", None))
    if args.player_command == "events":
        return gateway.events(args.token, since=args.since)
    if args.player_command == "legal-actions":
        return gateway.legal_actions(args.token, args.request_id)
    if args.player_command == "submit":
        if args.response_json:
            payload = json.loads(args.response_json)
        else:
            payload = json.loads(Path(args.response_file).read_text(encoding="utf-8"))
        return gateway.submit(
            args.token,
            args.request_id,
            payload["decision"],
            payload.get("message", ""),
            thoughts=payload.get("thoughts", ""),
        )
    raise ValueError(f"unknown player command: {args.player_command}")
