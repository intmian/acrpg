from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Event:
    seq: int
    type: str
    data: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PlayerConfig:
    id: str
    name: str
    type: str = "mock"
    strategy: int = 3
    chaos: int = 1
    style: str | None = None


@dataclass(frozen=True)
class PendingState:
    request_id: str
    action: str
    waiting_for: list[str]
    collected: list[str] = field(default_factory=list)
    parallel: bool = False


@dataclass(frozen=True)
class PlayerView:
    session_id: str
    player_id: str
    request_id: str | None
    action: str | None
    public: dict[str, Any]
    private: dict[str, Any]
    legal_actions: list[dict[str, Any]]
    message: str = ""


@dataclass(frozen=True)
class EngineResult:
    events: list[Event] = field(default_factory=list)
    pending: PendingState | None = None
    game_over: dict[str, Any] | None = None
    errors: list[str] = field(default_factory=list)

