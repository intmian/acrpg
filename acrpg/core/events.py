from __future__ import annotations

from dataclasses import asdict
import json
from pathlib import Path

from acrpg.core.types import Event


def append_event(path: Path, event: Event) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(asdict(event), ensure_ascii=False, separators=(",", ":")))
        fh.write("\n")


def read_events(path: Path) -> list[Event]:
    if not path.exists():
        return []
    events: list[Event] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        payload = json.loads(line)
        events.append(Event(seq=int(payload["seq"]), type=payload["type"], data=dict(payload.get("data", {}))))
    return events

