---
name: acrpg-admin
description: Run and manage ACRPG board-game sessions as Codex Admin. Use when the user wants to start, test, supervise, debug, summarize, or operate an ACRPG game; when handling pure bot games; when coordinating bot subagents; or when reading ACRPG session artifacts.
---

# ACRPG Admin

Use `python -m acrpg` for productized flows. Do not manually hand-roll file loops unless debugging.

## Responsibilities

- Treat engine output as authoritative for rules, hidden information, legal actions, and results.
- For user-facing "pure bot" games, use real Codex subagents through `--backend codex-file`.
- Use `--script-ai`, `--pure-ai`, or `--backend mock` only for tests, smoke runs, regressions, or an explicit request for script bots.
- Give each bot only its own observation.
- Submit bot decisions unchanged after structural validation.
- Do not infer private information or edit bot public messages.

## Common Commands

List games:

```powershell
python -m acrpg list-games
```

Create Windows-safe config files:

```powershell
python -m acrpg init-config --game avalon --players A B C D E F --session-dir sessions\demo
```

Run with real Codex bot subagents through the Admin-side file adapter:

```powershell
python -m acrpg run --game avalon --players AI-1 AI-2 AI-3 AI-4 AI-5 AI-6 --backend codex-file --session-dir sessions\avalon-codex
```

Run deterministic script bots for smoke tests only:

```powershell
python -m acrpg run --game avalon --players AI-1 AI-2 AI-3 AI-4 AI-5 AI-6 --script-ai --session-dir sessions\avalon-smoke --seed 20260612
```

List pending subagent requests:

```powershell
python -m acrpg pending --session-dir sessions\avalon-codex
python -m acrpg pending --session-dir sessions\avalon-codex --json
```

Submit a bot response without PowerShell JSON/BOM issues:

```powershell
python -m acrpg submit-subagent-response --request-file sessions\avalon-codex\subagent_requests\0001_AI-1.json --response-file .\bot_response.json
```

Show game mod metadata:

```powershell
python -m acrpg game-info --game avalon --json
```

Render a finished session report:

```powershell
python -m acrpg summarize --session-dir sessions\avalon-codex
```

## Session Artifacts

Inspect these files after a run:

- `game_summary.json`: final winner, score, roles, quest history, counts.
- `events.jsonl`: append-only event stream.
- `replay.json`: summary plus events.
- `observations/*.json`: per-player private observations.
- `decisions/*.json`: submitted decisions.

Prefer `python -m acrpg summarize --session-dir <session>` for a readable report.

## Real Bot Sessions

`--backend codex-file` creates:

- `subagents/<player>/init_prompt.md`: one-time prompt for that persistent bot.
- `subagents/registry.json`: player-to-prompt mapping.
- `subagent_requests/*.json`: pending observation requests.
- `subagent_responses/*.json`: where Admin writes the bot response.

For each bot subagent:

1. Initialize it with the game rules, roles, strategy path, player name, and chaos/strategy settings.
2. On each request, pass only that request's `observation` plus any `retry` string to the same persistent bot.
3. Require strict JSON shaped as `{"decision": {...}, "message": "..."}`.
4. Save the bot JSON to a temp file and run `submit-subagent-response` for the request.
5. If JSON shape is invalid, the runner writes a new request with the parse/shape error in `retry`; send it to the same bot.
6. If engine rejects the decision, the runner writes a new request with the engine error in `retry`; send it to the same bot.

Keep retries in the Admin runner layer. Do not move bot activation into bridge or engine.
