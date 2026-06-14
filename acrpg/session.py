"""Session file utilities for ACRPG CLI."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any


def default_session_dir(game_name: str) -> Path:
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    return Path("sessions") / f"{game_name}_{timestamp}"


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    tmp.replace(path)


def read_json(path: Path) -> Any:
    with open(path, "r", encoding="utf-8-sig") as f:
        return json.load(f)


def append_jsonl(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    events = []
    with open(path, "r", encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if line:
                events.append(json.loads(line))
    return events


def create_session_config(session_dir: Path, players: list[str], config: dict) -> None:
    session_dir.mkdir(parents=True, exist_ok=True)
    write_json(session_dir / "players.json", list(players))
    write_json(session_dir / "config.json", dict(config))
    (session_dir / "observations").mkdir(exist_ok=True)
    (session_dir / "decisions").mkdir(exist_ok=True)
    write_json(session_dir / "status.json", {"status": "initialized"})
