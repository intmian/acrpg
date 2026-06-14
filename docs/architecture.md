# ACRPG Architecture

ACRPG keeps deterministic game truth separate from AI orchestration and UI presentation.

## Layer Ownership

`acrpg/core` owns generic engine and bot primitives:

- event, snapshot, id, and dataclass types
- `GameEngine` protocol shape
- generic public player profile fields: name, strategy, chaos, style, persona, talkativeness, fallibility
- generic Codex communication in `core/bot.py`
- structured response schema and parsing
- Codex command execution, workspace isolation, and execution error wrapping

`acrpg/core` must not encode Avalon, Texas Hold'em, or any other game-specific policy.

`acrpg/games/<game>` owns module-specific behavior:

- game rules and deterministic state transitions
- public/private observations
- legal action generation and validation
- Codex prompt organization for that module
- internal script AI policy for smoke tests and regression checks
- references to module rules, roles, strategy, and style files

`acrpg/games/registry.py` is the module catalog. It maps a game key to:

- display label
- valid player counts
- engine factory
- snapshot restore factory
- Codex prompt builder
- internal script AI policy

`acrpg/workers` owns worker lifecycle and dispatch:

- `CodexCliWorker` adapts a player/session to the generic `CodexBotRuntime`
- `CodexCliWorker` maintains per-player workspace continuity files: `identity.md`, `memory.md`, `affect.json`, and `relations.json`
- `MockWorker` is an internal script AI adapter and delegates decisions to the active game module
- `WorkerManager` selects the adapter and injects module prompt/script policies

`acrpg/server` owns local API and persistence:

- session creation and loading
- player-token gateway
- event and observer log persistence
- orchestration to completion
- local static/API server
- asynchronous run start/status APIs for the Web UI

The server creates and restores games through `acrpg/games/registry.py`; it should not import concrete game engines directly.

`web` owns the user-facing game room:

- Chinese ACRPG room shell
- preparation mode for module, theme, seed, model, thinking, and AI player configuration
- live mode for player cards, selected-player speech/thought history, and battle state
- random room draft generation through `web/src/themePresets.js`
- live status normalization through `web/src/liveModel.js`
- visible running state with elapsed time and current pending action for long Codex runs

The Web UI uses product language `AI`. It does not expose the internal script AI backend.

## Bot Boundary

Generic bot concerns belong in `acrpg/core/bot.py`:

- how to call `codex exec`
- how to pass model and reasoning effort
- how to pass generic workspace and turn metadata into prompt builders
- how to require a structured response
- how to parse the output
- how to report missing `codex` or failed execution

Module-specific bot concerns belong in `acrpg/games/<game>/bot.py`:

- which rules, roles, strategy, and style files should be referenced
- how to phrase module constraints
- how to translate public persona/theme fields into game-appropriate behavior
- how to include the current `PlayerView`
- how to shape first-turn versus follow-up prompts for that game
- how the internal script AI makes deterministic test decisions

Avalon-specific prompt policy includes role-concealment guidance for all blue roles, not only Merlin. Merlin hides night knowledge, Percival avoids exposing the exact Merlin/Morgana pair too early, and loyal servants reason only from public evidence.

Avalon Codex prompts send the full engine observation on a player's first decision, then use shorter follow-up prompts with the current request, compact public snapshot, private state, and recent public updates. Per-player workspace files provide continuity for memory, table relationships, and affect so follow-up prompts do not need to repeat all static instructions every turn.

## User-Facing AI Model

The user-facing UI has one concept: AI players.

The internal script AI backend remains available through CLI smoke tests and automated tests. It exists to keep regression checks fast and deterministic, not as a user-visible play mode.

## Run API Contract

The Web UI starts Codex-backed games with:

```text
GET /api/run/start?...&run_id=<id>
```

The response returns immediately:

```json
{
  "run_id": "run_example",
  "status": "started"
}
```

The UI then polls:

```text
GET /api/runs/<run_id>
```

Run status payloads include:

- `status`: `starting`, `running`, `complete`, or `error`
- `players`: public player profiles
- `public_state`: current engine public state
- `pending`: current request id, action, waiting players, collected players, and parallel flag
- `events`: persisted engine events
- `observer_log`: public message plus private spectator trace records
- `summary`: final summary when complete

The synchronous `/api/smoke` endpoint remains for tests and CLI-style smoke calls.

## API Error Contract

The local API returns JSON errors for run failures:

```json
{
  "ok": false,
  "code": "RuntimeError",
  "error": "Codex executable not found: codex. Install Codex CLI or run an internal script smoke test."
}
```

This prevents browser-side `Failed to fetch` messages when the backend can report a concrete problem.
