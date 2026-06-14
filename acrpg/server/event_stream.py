from __future__ import annotations

from dataclasses import asdict

from acrpg.core.types import Event


def events_since(events: list[Event], since: int = 0) -> list[dict]:
    return [asdict(event) for event in events if event.seq > since]

