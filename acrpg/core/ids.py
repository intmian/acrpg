from __future__ import annotations

import secrets


def new_session_id() -> str:
    return f"sess_{secrets.token_hex(8)}"


def new_request_id() -> str:
    return f"req_{secrets.token_hex(8)}"


def new_token(session_id: str, player_id: str) -> str:
    del session_id, player_id
    return f"tok_{secrets.token_urlsafe(24)}"

