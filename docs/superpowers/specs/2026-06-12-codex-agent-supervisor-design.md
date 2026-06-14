# Codex Agent Supervisor Refactor Design

## Goal

Refactor the project from a Claude Code file-bridge model into a Codex-driven board-game arena where:

- The engine remains the only authority for game rules, legal actions, hidden information, and win conditions.
- Admin only activates the right human or bot player at the right time and submits the returned decision.
- Bot memory lives inside each bot subagent's single-game conversation.
- The project does not restore bot memory, bot conversations, or admin reasoning state.
- If the engine process crashes, the supervisor restarts it from the latest engine snapshot and resumes from the engine's current pending action.

## Non-Goals

- No cross-game bot memory.
- No project-level bot memory files.
- No replay-based recovery of every admin or bot message.
- No HTTP or WebSocket service in the first refactor.
- No attempt to recover a decision that was in-flight when the engine crashed before writing a snapshot.

If the engine crashes while processing a submit, the supervisor treats that submit as not committed unless the restored snapshot proves otherwise. Admin can re-activate the player and resubmit.

## Architecture

The target structure keeps three responsibilities separate:

```text
Admin (Codex)
  - creates/reuses bot subagents for one game
  - tells bots where to read rules and strategy docs
  - asks engine for observations
  - submits bot/human decisions unchanged

Bridge / Supervisor
  - owns the engine subprocess
  - restarts engine after crash
  - restores from the latest snapshot
  - exposes pending tasks and broadcasts to Admin

Engine
  - owns deterministic game state
  - validates every decision
  - computes legal actions and private views
  - writes snapshots after committed state transitions
```

Admin must not assemble hidden information itself. Bot-visible state must come from the engine observation interface.

## Engine Protocol Changes

Add explicit query commands around pending actions and observation:

```json
{"cmd":"query","what":"pending_status"}
{"cmd":"query","what":"observe","player":"Alice"}
```

`pending_status` returns the current pending action without private player data:

```json
{
  "type": "info",
  "data": {
    "pending_action": "vote_team",
    "waiting_for": ["Alice", "Bob"],
    "collected": ["Chen"],
    "parallel": true
  }
}
```

`observe` returns the complete view for exactly one player:

```json
{
  "type": "observation",
  "player": "Alice",
  "action": "vote_team",
  "public": {},
  "private": {},
  "legal": [],
  "message": "Please vote on the current team.",
  "context": {}
}
```

For active `action_request` and `action_requests`, the engine may still emit full request objects. The important invariant is that Admin can always reconstruct the current required player view after an engine restart by calling `pending_status` and then `observe` for each waiting player.

## Snapshot Contract

The engine already dumps game state. This refactor tightens the contract:

- Save a snapshot after `init` and after every successfully handled `submit`.
- Snapshot includes pending action, pending players, collected decisions, and current public history.
- Snapshot does not include bot memory or subagent identifiers.
- Keep the latest snapshot per game or per session. Per-session naming is preferred once session ids exist.

The first implementation can continue using the existing `.snapshots/snapshot_<game>_<timestamp>.json` pattern and latest-file lookup.

## Bridge / Supervisor Behavior

The current bridge blocks on decision files. It should evolve into a supervisor with these behaviors:

1. Start `engine/core.py --game <game>` for a new game, or `--restore <snapshot>` for recovery.
2. Track whether the engine subprocess is alive before reads and writes.
3. On unexpected engine exit:
   - record `engine_error.json` with the crash details if available.
   - find the latest compatible snapshot.
   - restart `engine/core.py --game <game> --restore <snapshot>`.
   - call `query pending_status`.
   - write fresh pending task files based on `observe`.
4. Preserve the existing timeout fallback for bot decisions, but treat it as an admin policy rather than engine logic.

The supervisor should avoid embedding prompt construction. Prompting and subagent activation remain Admin responsibilities.

## Admin Flow

At game setup:

1. Admin asks the user for game, players, human seats, bot strategy levels, chaos values, and Texas style if needed.
2. Admin starts the supervisor.
3. For each bot player, Admin creates one subagent for the current game.
4. Admin gives the bot:
   - its player name.
   - the game name.
   - paths to rules, roles, and strategy docs.
   - its strategy level, chaos value, and optional style.
   - the rule that all game facts must come from engine observations.

During play:

1. Admin reads pending task information from the supervisor or asks the engine for `pending_status`.
2. For each pending bot, Admin activates that same bot subagent and passes the engine observation for that player.
3. For a human, Admin displays the engine observation and waits for user input.
4. Admin submits the returned JSON unchanged.
5. If the engine rejects the action, Admin reports the engine error and re-asks the same player.

## Bot Strategy Material

Strategies should move out of prompt code into readable static files:

```text
strategies/
  avalon/
    level_1.md
    level_2.md
    level_3.md
    level_4.md
    level_5.md
  texas_holdem/
    level_1.md
    level_2.md
    level_3.md
    level_4.md
    level_5.md
    styles/
      TAG.md
      LAG.md
      Rock.md
      Maniac.md
      Calling Station.md
```

Prompt builders can remain as formatting helpers, but they should reference these files instead of containing all strategy content inline. This makes it possible for bots to read rules and strategy as part of their own initialization.

## Configuration Cleanup

Unify player config across games:

```json
{
  "is_human": {"Alice": true},
  "strategies": {"Bot1": 3},
  "chaos_values": {"Bot1": 1},
  "styles": {"Bot1": "TAG"}
}
```

Avalon currently reads `config["humans"]`, while the docs and Texas use `config["is_human"]`. The refactor should make Avalon use `is_human`, with temporary compatibility for `humans` during migration.

## Error Handling

Engine validation errors remain authoritative. Admin and bridge do not validate game rules.

Supervisor-level errors:

- No snapshot found after crash: stop and report that the engine cannot be recovered.
- Snapshot restore fails: stop and report the restore error.
- Observation query fails after restore: stop and report the engine error.
- Bot timeout: submit the configured fallback decision or ask the user whether to continue, depending on game mode.

## Testing

Focused tests should cover:

- Avalon and Texas initialize with `is_human` and emit human info correctly.
- `pending_status` reports waiting players after sequential and parallel actions.
- `observe(player)` returns only that player's private view.
- Engine snapshot restore preserves pending action and pending players.
- Supervisor restarts a killed engine from the latest snapshot and emits fresh pending task files.
- Duplicate submit after restart is either accepted only when still pending or rejected by the engine with a clear error.

## First Implementation Slice

The first practical implementation should be:

1. Add `observe` query support to `BaseGame` contract and both games.
2. Normalize query response payloads so structured data is returned as data, not JSON strings inside `message`.
3. Fix Avalon `is_human` config compatibility.
4. Add latest-snapshot discovery and engine restart logic to the bridge.
5. Add minimal strategy docs for the existing prompt content.
6. Update `AGENTS.md` from Claude-specific wording to Codex Admin, Bot Subagent, Supervisor, and Engine boundaries.

This keeps the first refactor small enough to verify while moving the architecture to the intended Codex model.
