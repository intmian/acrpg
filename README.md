# ACRPG

ACRPG is a local deterministic board-game runner for AI and human players.

The rewrite branch separates the system into:

- deterministic game engines under `acrpg/games`
- token-scoped player views through `acrpg/server/gateway.py`
- session storage under `sessions/`
- mock and Codex CLI worker adapters under `acrpg/workers`
- a React + Ant Design web UI under `web/`, with built assets in `web/dist/`

## Run Tests

```powershell
python -m unittest discover -v
```

## Run a Mock Avalon Game

```powershell
python -m acrpg smoke --seed 123
python -m acrpg smoke --seed 123 --players 6 --levels 1,2,3,4,5,2 --model gpt-5.5 --thinking xhigh
```

## Run Other Backends

```powershell
python -m acrpg smoke --game texas_holdem --players 4 --seed 123
python -m acrpg smoke --game avalon --players 5 --backend codex-cli --seed 124 --model gpt-5.5 --thinking low
```

## Start the Local Web UI

```powershell
python -m acrpg serve --host 127.0.0.1 --port 8765
```

Open `http://127.0.0.1:8765` to configure AI levels, randomize player levels, select mock or Codex CLI mode, set admin AI model/thinking, and view battle status plus spectator thoughts.

## User Manual

See [docs/user_manual.md](docs/user_manual.md) for the current user-facing feature list and usage guide.

## Player Gateway

External AI workers should use player-scoped commands instead of reading session files directly:

```powershell
python -m acrpg player view --token <token>
python -m acrpg player events --token <token> --since 0
python -m acrpg player legal-actions --token <token> --request-id <request_id>
python -m acrpg player submit --token <token> --request-id <request_id> --response-file response.json
```
