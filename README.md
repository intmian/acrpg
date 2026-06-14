# ACRPG

ACRPG is a local deterministic board-game runner for AI and human players.

The current branch separates the system into:

- deterministic game engines under `acrpg/games`
- game module registrations under `acrpg/games/registry.py`
- generic bot/Codex runtime primitives under `acrpg/core/bot.py`
- token-scoped player views through `acrpg/server/gateway.py`
- session storage under `sessions/`
- worker adapters under `acrpg/workers`
- a React + Ant Design web UI under `web/`, with built assets in `web/dist/`
- frontend room generation and live-run view models under `web/src/themePresets.js` and `web/src/liveModel.js`

The user-facing product language is always `AI`. The script-driven AI path is kept for tests, smoke runs, and regression checks only; it is not exposed in the Web UI.

## Run Tests

```bash
python3 -m unittest discover -v
```

## Run Internal Smoke Games

```bash
python3 -m acrpg smoke --seed 123
python3 -m acrpg smoke --seed 123 --players 6 --levels 1,2,3,4,5,2 --model gpt-5.5 --thinking medium
python3 -m acrpg smoke --seed 123 --players 5 --names '诸葛亮|周瑜|鲁肃|曹操|庞统' --chaos 1,2,1,3,2 --talk 4,4,3,4,3
python3 -m acrpg smoke --game texas_holdem --players 4 --seed 123
```

These smoke commands use the internal script AI backend unless `--backend codex-cli` is passed.

## Run Codex CLI AI

Install the `codex` CLI first, then run:

```bash
python3 -m acrpg smoke --game avalon --players 5 --backend codex-cli --seed 124 --model gpt-5.5 --thinking low
python3 -m acrpg smoke --game texas_holdem --players 2 --backend codex-cli --seed 321 --model gpt-5.5 --thinking low
```

## Start the Local Web UI

```bash
python3 -m acrpg serve --host 127.0.0.1 --port 8765
```

Open `http://127.0.0.1:8765` to use the ACRPG game room. The Web UI is module-oriented and split into two top-level tabs:

- `准备室`: choose the game module, theme, seed, player count, model, thinking effort, and each AI player's name/persona/style/level/chaos/talkativeness/fallibility.
- `对局现场`: after starting a run, show player cards on the left and live battle state, global progress, and round activity on the right.

Each page load creates a fresh room draft with a random Chinese story theme, seed, AI levels, chaos values, names, and personas. Choosing a theme preset updates player names and personalities immediately. The default thinking effort is `medium`.

Runs start through `GET /api/run/start` and are observed through `GET /api/runs/<run_id>`, so the browser enters the live view immediately instead of waiting on a long blocking request. The older `GET /api/smoke` endpoint remains available for synchronous smoke tests.

The Web UI always uses the Codex CLI AI backend. If `codex` is not installed, the API returns a JSON error instead of dropping the browser request.

## Frontend Development

```bash
npm install
npm run build
```

`python3 -m acrpg serve` serves the built `web/dist` assets. During frontend work, use Vite separately as needed:

```bash
npm run dev
```

## Documentation

See [docs/user_manual.md](docs/user_manual.md) for the current user-facing feature list and usage guide.
See [docs/architecture.md](docs/architecture.md) for layer ownership, module registration, and bot boundary notes.

## Player Gateway

External AI workers should use player-scoped commands instead of reading session files directly:

```bash
python3 -m acrpg player view --token <token>
python3 -m acrpg player events --token <token> --since 0
python3 -m acrpg player legal-actions --token <token> --request-id <request_id>
python3 -m acrpg player submit --token <token> --request-id <request_id> --response-file response.json
```
