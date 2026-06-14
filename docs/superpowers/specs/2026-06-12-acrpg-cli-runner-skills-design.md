# ACRPG CLI, Runner, and Skills Refactor Design

## Goal

Provide a productized Codex-driven board-game workflow around the existing deterministic engine:

- `python -m acrpg` becomes the stable CLI entry point.
- Game modules remain rule-only plugins under `engine/games`.
- Admin-side runner supports deterministic script-bot validation without moving bot logic into bridge.
- Session output contains observations, decisions, events, replay, and summary artifacts.
- Separate project skills guide Admin and Bot behavior.

## Boundaries

Engine:

- Owns rules, state, validation, hidden information, observations, snapshots, and game result.
- Exposes the existing JSON-line protocol and game `Game` classes.
- Does not know Codex, subagents, runner, or skills.

Bridge / Supervisor:

- Owns engine subprocess and file bridge behavior.
- Restarts engine from snapshots.
- Does not spawn bots or parse bot prompts.

ACRPG CLI / Runner:

- Creates session directories.
- Generates config files without shell JSON quoting.
- Runs deterministic script-bot validation through engine observations and submissions.
- Splits per-player observations.
- Validates bot output shape before submission.
- Exports `events.jsonl`, `replay.json`, and `game_summary.json`.

Skills:

- `acrpg-admin`: guide Codex/Admin orchestration.
- `acrpg-bot-player`: guide bot subagents.
- Skills do not replace CLI behavior; they describe how agents should use it.

## CLI Surface

Initial commands:

```text
python -m acrpg list-games
python -m acrpg init-config --game avalon --players A B C D E F --session-dir sessions/demo
python -m acrpg run --game avalon --players A B C D E F --script-ai --session-dir sessions/demo --seed 20260612
```

`run --script-ai` uses a deterministic built-in mock AI backend. It validates the complete engine/runner/session path before real Codex subagents are involved. The legacy `--pure-ai` flag is a compatibility alias for this test-only mode; it is not the default for user-facing pure bot games.

## Session Layout

```text
sessions/<session_id>/
  players.json
  config.json
  status.json
  events.jsonl
  replay.json
  game_summary.json
  observations/
    0001_AI-1.json
  decisions/
    0001_AI-1.json
```

Events are append-only JSON lines. Summary is a compact final artifact for humans and tests.

## Bot Output Handling

Runner accepts internal backend decisions shaped as:

```json
{"decision": {"action": "approve"}, "message": "optional public message"}
```

Runner validates:

- response is a mapping.
- `decision` exists and is a mapping.
- `message` is absent or a string.

Game legality remains engine responsibility.

## Skill Placement

Create project-local skills:

```text
skills/acrpg-admin/SKILL.md
skills/acrpg-bot-player/SKILL.md
```

They are source artifacts for this project. If the user wants auto-discovery later, they can be copied or installed into `$CODEX_HOME/skills`.

## Compatibility Fixes

- Replace PowerShell 5.1-incompatible `utf8NoBOM` documentation with Python-based JSON config generation.
- Ensure bridge clears pending task files on `game_over`.

## Verification

- Unit tests cover CLI config generation, script-bot runner summary, bot response validation, and bridge terminal cleanup.
- Smoke test runs `python -m acrpg run --game avalon --players AI-1 ... AI-6 --script-ai`.
