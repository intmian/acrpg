# ACRPG

ACRPG is a local deterministic board-game runner for AI and human players.

The rewrite branch separates the system into:

- deterministic game engines under `acrpg/games`
- token-scoped player views through `acrpg/server/gateway.py`
- session storage under `sessions/`
- mock and Codex CLI worker adapters under `acrpg/workers`
- a no-build local web UI under `web/`

## Run Tests

```powershell
python -m unittest discover -v
```

## Run a Mock Avalon Game

```powershell
python -m acrpg smoke --seed 123
```

## Start the Local Web UI

```powershell
python -m acrpg serve --host 127.0.0.1 --port 8765
```

Open `http://127.0.0.1:8765`.

## Player Gateway

External AI workers should use player-scoped commands instead of reading session files directly:

```powershell
python -m acrpg player view --token <token>
python -m acrpg player events --token <token> --since 0
python -m acrpg player legal-actions --token <token> --request-id <request_id>
python -m acrpg player submit --token <token> --request-id <request_id> --response-file response.json
```

