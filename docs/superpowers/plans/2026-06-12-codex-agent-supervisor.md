# Codex Agent Supervisor Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the first working Codex supervisor slice: engine observations, structured query data, Avalon `is_human` compatibility, engine crash restart from latest snapshot, strategy docs, and updated Codex-facing project instructions.

**Architecture:** Keep the engine authoritative for game state and observations. Keep bridge as a lightweight supervisor that owns the engine subprocess and can restart it from the latest snapshot. Keep Admin and bot subagent behavior out of engine and bridge code.

**Tech Stack:** Python standard library, `unittest`, existing JSON-line engine protocol, existing file bridge protocol.

---

## File Structure

- Modify `engine/base_game.py`: make `_info` support structured `data`; add `_observation` helper.
- Modify `engine/games/avalon.py`: add `observe` and structured `pending_status`; fix `is_human` config compatibility.
- Modify `engine/games/texas_holdem.py`: add `observe` and structured `pending_status`; return structured query data.
- Modify `engine/bridge.py`: add latest-snapshot lookup and restart-on-engine-exit recovery.
- Create `tests/test_engine_observation.py`: protocol-level tests for structured observations and restore-preserved pending state.
- Create `tests/test_bridge_supervisor.py`: unit tests for latest snapshot lookup and recovered pending task emission helpers.
- Create `strategies/avalon/*.md` and `strategies/texas_holdem/*.md`: static strategy material for bot initialization.
- Modify `AGENTS.md`: update boundaries from Claude-centric bridge to Codex Admin, Bot Subagent, Supervisor, and Engine.

No git commit steps are included because `C:\GITHUB\acrpg` currently has no `.git` repository.

---

### Task 1: Engine Observation Tests

**Files:**
- Create: `tests/test_engine_observation.py`
- Modify later: `engine/base_game.py`
- Modify later: `engine/games/avalon.py`
- Modify later: `engine/games/texas_holdem.py`

- [ ] **Step 1: Write failing tests for Avalon `is_human`, `pending_status`, `observe`, and restore**

Create `tests/test_engine_observation.py` with this content:

```python
import unittest

from engine.games.avalon import Game as AvalonGame
from engine.games.texas_holdem import Game as TexasGame


class EngineObservationTests(unittest.TestCase):
    def test_avalon_is_human_uses_shared_config_key(self):
        game = AvalonGame()
        resp = game.init(["A", "B", "C", "D", "E"], {"is_human": {"A": True}})

        self.assertEqual(resp["type"], "init_result")
        self.assertEqual([info["player"] for info in resp["human_infos"]], ["A"])

    def test_avalon_pending_status_and_observe_after_init(self):
        game = AvalonGame()
        resp = game.init(["A", "B", "C", "D", "E"], {"is_human": {"A": True}})
        captain = resp["next"]["player"]

        pending = game.query("pending_status")
        self.assertEqual(pending["type"], "info")
        self.assertEqual(pending["data"]["pending_action"], "nominate_team")
        self.assertEqual(pending["data"]["waiting_for"], [captain])
        self.assertFalse(pending["data"]["parallel"])

        obs = game.query("observe", player=captain)
        self.assertEqual(obs["type"], "observation")
        self.assertEqual(obs["player"], captain)
        self.assertEqual(obs["action"], "nominate_team")
        self.assertIn("public", obs)
        self.assertIn("private", obs)
        self.assertEqual(obs["legal"][0]["action"], "nominate_team")

    def test_avalon_restore_preserves_pending_observation(self):
        original = AvalonGame()
        resp = original.init(["A", "B", "C", "D", "E"], {})
        captain = resp["next"]["player"]
        dumped = original.dump()

        restored = AvalonGame()
        restored.load(dumped)

        pending = restored.query("pending_status")
        self.assertEqual(pending["data"]["waiting_for"], [captain])

        obs = restored.query("observe", player=captain)
        self.assertEqual(obs["type"], "observation")
        self.assertEqual(obs["player"], captain)
        self.assertEqual(obs["action"], "nominate_team")

    def test_texas_pending_status_and_observe_after_init(self):
        game = TexasGame()
        resp = game.init(["A", "B"], {"is_human": {"A": True}, "total_hands": 1})
        actor = resp["next"]["player"]

        pending = game.query("pending_status")
        self.assertEqual(pending["type"], "info")
        self.assertEqual(pending["data"]["pending_action"], "betting")
        self.assertEqual(pending["data"]["waiting_for"], [actor])
        self.assertFalse(pending["data"]["parallel"])

        obs = game.query("observe", player=actor)
        self.assertEqual(obs["type"], "observation")
        self.assertEqual(obs["player"], actor)
        self.assertEqual(obs["action"], "betting")
        self.assertIn("hole_cards", obs["private"])
        self.assertGreaterEqual(len(obs["legal"]), 1)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run tests and verify they fail**

Run:

```powershell
python -m unittest tests.test_engine_observation -v
```

Expected: at least the Avalon `is_human` test and `observe` query tests fail because the implementation does not exist yet.

---

### Task 2: Structured Info and Observation Helpers

**Files:**
- Modify: `engine/base_game.py`
- Test: `tests/test_engine_observation.py`

- [ ] **Step 1: Add structured helper methods**

In `engine/base_game.py`, replace `_info(text: str)` with:

```python
    @staticmethod
    def _info(data: Any = None, message: str = "") -> dict:
        """纯信息应答（如 query 结果）。"""
        resp: dict[str, Any] = {"type": "info"}
        if message:
            resp["message"] = message
        if data is not None:
            resp["data"] = data
        return resp
```

Then add this helper near `_action`:

```python
    @staticmethod
    def _observation(player: str, action: str, public: dict, private: dict,
                     legal: list, message: str = "",
                     context: dict | None = None) -> dict:
        """构造单个玩家的当前可见观察。"""
        resp: dict[str, Any] = {
            "type": "observation",
            "player": player,
            "action": action,
            "public": public,
            "private": private,
            "legal": legal,
            "message": message,
        }
        if context:
            resp["context"] = context
        return resp
```

- [ ] **Step 2: Run tests and keep expected failures localized**

Run:

```powershell
python -m unittest tests.test_engine_observation -v
```

Expected: tests still fail on game query implementations, not because `_info` or `_observation` are missing.

---

### Task 3: Avalon Observation Query

**Files:**
- Modify: `engine/games/avalon.py`
- Test: `tests/test_engine_observation.py`

- [ ] **Step 1: Add config compatibility and observation helpers**

In `engine/games/avalon.py`, change human detection in `_make_parallel_human_info` to use:

```python
            is_human = (
                self.config.get("is_human", {}).get(name, False)
                or self.config.get("humans", {}).get(name, False)
            )
```

Add methods:

```python
    def _pending_status(self) -> dict:
        waiting = [p for p in self._pending_players if p not in self._pending_decisions]
        return {
            "pending_action": self._pending_action,
            "waiting_for": waiting,
            "collected": list(self._pending_decisions.keys()),
            "parallel": len(waiting) > 1,
        }

    def _observe(self, player: str) -> dict:
        if player not in self.players:
            return self._error(f"未知玩家: {player}")
        if player not in self._pending_players:
            return self._error(f"当前不需要 {player} 的决策（阶段: {self._pending_action}）")
        if player in self._pending_decisions:
            return self._error(f"{player} 的决策已经提交，正在等待其他玩家。")

        action = self._pending_action
        public = self._public_state()
        private = self._private_state(player)

        if action == "nominate_team":
            size = self.quest_sizes[self.round - 1]
            return self._observation(
                player, action, public, private, self._legal_actions(player),
                f"你是本轮的队长，请提名 {size} 名玩家组成任务队伍。",
            )
        if action == "discuss":
            return self._observation(
                player, action, public, private,
                [{"action": "speak", "message": "自由发言"}, {"action": "pass", "message": "跳过"}],
                "自由讨论时间。你可以发言或跳过。",
            )
        if action == "vote_team":
            return self._observation(
                player, action, public, private,
                [{"action": "approve"}, {"action": "reject"}],
                f"请对当前队伍 [{', '.join(self.current_team)}] 投票: approve 或 reject。",
            )
        if action == "quest_card":
            if self.player_sides[player] == "blue":
                legal = [{"action": "success"}]
                message = "你是蓝方队员，必须出成功。请出牌。"
            else:
                legal = [{"action": "success"}, {"action": "fail"}]
                message = "你是红方队员，可以出成功或失败。请出牌。"
            return self._observation(player, action, public, private, legal, message)
        if action == "assassinate":
            legal = [{"action": "assassinate", "target": name}
                     for name in self.players
                     if self.player_sides[name] == "blue"]
            return self._observation(
                player, action, public, private, legal,
                "蓝方已完成3个任务！你是刺客，请指认梅林。",
            )
        return self._error(f"内部错误：未知等待阶段 {action}")
```

- [ ] **Step 2: Return structured query data**

Update `query` branches so `public_state`, `private_state`, `chat_log`, `vote_detail`, `game_result`, and `pending_status` return `_info(<dict-or-list>)` instead of JSON strings. Add:

```python
        elif what == "observe":
            if player:
                return self._observe(player)
            return self._error("observe 需要指定 player")
        elif what == "pending_status":
            return self._info(self._pending_status())
```

- [ ] **Step 3: Run Avalon tests**

Run:

```powershell
python -m unittest tests.test_engine_observation.EngineObservationTests.test_avalon_is_human_uses_shared_config_key tests.test_engine_observation.EngineObservationTests.test_avalon_pending_status_and_observe_after_init tests.test_engine_observation.EngineObservationTests.test_avalon_restore_preserves_pending_observation -v
```

Expected: Avalon tests pass.

---

### Task 4: Texas Observation Query

**Files:**
- Modify: `engine/games/texas_holdem.py`
- Test: `tests/test_engine_observation.py`

- [ ] **Step 1: Add pending status and observe methods**

In `engine/games/texas_holdem.py`, add:

```python
    def _pending_status(self) -> dict:
        if not self.players or self.current_round in ("showdown", "settle"):
            return {
                "pending_action": "",
                "waiting_for": [],
                "collected": [],
                "parallel": False,
            }
        player = self.players[self.current_player_idx]
        if self.eliminated.get(player, False):
            waiting = []
        else:
            waiting = [player]
        return {
            "pending_action": "betting" if waiting else "",
            "waiting_for": waiting,
            "collected": [],
            "parallel": False,
        }

    def _observe(self, player: str) -> dict:
        if player not in self.players:
            return self._error(f"未知玩家: {player}")
        expected = self.players[self.current_player_idx]
        if player != expected:
            return self._error(f"当前轮到 {expected}，不是你({player})。")

        round_cn = {"preflop": "翻牌前", "flop": "翻牌", "turn": "转牌", "river": "河牌"}
        return self._observation(
            player=player,
            action="betting",
            public=self._public_state(),
            private=self._private_state(player),
            legal=self._betting_legal(player),
            message=f"轮到你了（{round_cn.get(self.current_round, self.current_round)}）。请行动。",
        )
```

- [ ] **Step 2: Return structured query data**

Update `query` so existing branches return `_info(<dict-or-list>)`, add `observe`, and add `pending_status`.

```python
        elif what == "observe":
            if player:
                return self._observe(player)
            return self._error("observe 需要指定 player")
        elif what == "pending_status":
            return self._info(self._pending_status())
```

- [ ] **Step 3: Run all observation tests**

Run:

```powershell
python -m unittest tests.test_engine_observation -v
```

Expected: all tests in `tests.test_engine_observation` pass.

---

### Task 5: Bridge Supervisor Recovery Helpers

**Files:**
- Modify: `engine/bridge.py`
- Create: `tests/test_bridge_supervisor.py`

- [ ] **Step 1: Write failing bridge helper tests**

Create `tests/test_bridge_supervisor.py` with:

```python
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import bridge


class BridgeSupervisorTests(unittest.TestCase):
    def test_find_latest_snapshot_uses_newest_matching_game_snapshot(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            old_path = root / "snapshot_avalon_20260612_100000.json"
            new_path = root / "snapshot_avalon_20260612_110000.json"
            other_path = root / "snapshot_texas_holdem_20260612_120000.json"
            old_path.write_text(json.dumps({"game": "avalon"}), encoding="utf-8")
            new_path.write_text(json.dumps({"game": "avalon"}), encoding="utf-8")
            other_path.write_text(json.dumps({"game": "texas_holdem"}), encoding="utf-8")

            self.assertEqual(bridge._find_latest_snapshot("avalon", root), str(new_path))

    def test_write_recovered_pending_tasks_writes_single_observation(self):
        with tempfile.TemporaryDirectory() as td:
            task_dir = Path(td)
            pending = {"waiting_for": ["Alice"]}
            observations = {
                "Alice": {
                    "type": "observation",
                    "player": "Alice",
                    "action": "vote_team",
                    "public": {},
                    "private": {},
                    "legal": [{"action": "approve"}],
                    "message": "vote",
                }
            }

            bridge._write_recovered_pending_tasks(str(task_dir), pending, observations)

            data = json.loads((task_dir / bridge.FILE_TASK).read_text(encoding="utf-8"))
            self.assertEqual(data["type"], "action_request")
            self.assertEqual(data["player"], "Alice")

    def test_write_recovered_pending_tasks_writes_parallel_observations(self):
        with tempfile.TemporaryDirectory() as td:
            task_dir = Path(td)
            pending = {"waiting_for": ["Alice", "Bob"]}
            observations = {
                name: {
                    "type": "observation",
                    "player": name,
                    "action": "vote_team",
                    "public": {},
                    "private": {},
                    "legal": [{"action": "approve"}],
                    "message": "vote",
                }
                for name in pending["waiting_for"]
            }

            bridge._write_recovered_pending_tasks(str(task_dir), pending, observations)

            data = json.loads((task_dir / bridge.FILE_TASKS).read_text(encoding="utf-8"))
            self.assertEqual([item["player"] for item in data], ["Alice", "Bob"])
            self.assertTrue(all(item["type"] == "action_request" for item in data))


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run bridge tests and verify failure**

Run:

```powershell
python -m unittest tests.test_bridge_supervisor -v
```

Expected: tests fail because `_find_latest_snapshot` and `_write_recovered_pending_tasks` do not exist.

- [ ] **Step 3: Implement latest snapshot and observation conversion helpers**

Add to `engine/bridge.py`:

```python
def _find_latest_snapshot(game_name: str, snapshot_dir: Path = PROJECT_ROOT / ".snapshots") -> str | None:
    candidates = sorted(
        snapshot_dir.glob(f"snapshot_{game_name}_*.json"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for path in candidates:
        try:
            with open(path, "r", encoding="utf-8") as f:
                payload = json.load(f)
            if payload.get("game") == game_name:
                return str(path)
        except (OSError, json.JSONDecodeError):
            continue
    return None


def _action_request_from_observation(obs: dict) -> dict:
    req = dict(obs)
    req["type"] = "action_request"
    return req


def _write_recovered_pending_tasks(task_dir: str, pending: dict, observations: dict[str, dict]) -> None:
    waiting = pending.get("waiting_for", [])
    requests = [_action_request_from_observation(observations[name]) for name in waiting]
    if len(requests) == 1:
        _write_task(task_dir, requests[0])
    elif requests:
        _write_tasks(task_dir, requests)
```

- [ ] **Step 4: Implement subprocess recovery flow**

Add helper:

```python
def _query_engine(proc: subprocess.Popen, cmd: dict) -> dict | None:
    _send(proc, cmd)
    return _recv(proc)


def _recover_engine(game_name: str, task_dir: str) -> subprocess.Popen | None:
    snapshot = _find_latest_snapshot(game_name)
    if snapshot is None:
        _write_error(task_dir, {"message": f"引擎崩溃，且找不到 {game_name} 的快照。"})
        return None

    proc = _start_engine(game_name, snapshot)
    ready = _recv(proc)
    if ready is None or ready.get("type") == "error":
        _write_error(task_dir, ready or {"message": "引擎恢复失败。"})
        _terminate(proc)
        return None

    pending_resp = _query_engine(proc, {"cmd": "query", "what": "pending_status"})
    if pending_resp is None or pending_resp.get("type") == "error":
        _write_error(task_dir, pending_resp or {"message": "恢复后查询 pending_status 失败。"})
        _terminate(proc)
        return None

    pending = pending_resp.get("data", {})
    observations = {}
    for player in pending.get("waiting_for", []):
        obs = _query_engine(proc, {"cmd": "query", "what": "observe", "player": player})
        if obs is None or obs.get("type") == "error":
            _write_error(task_dir, obs or {"message": f"恢复后查询 {player} 观察失败。"})
            _terminate(proc)
            return None
        observations[player] = obs

    _write_recovered_pending_tasks(task_dir, pending, observations)
    return proc
```

Then update `run_bridge` so when `_recv(proc)` returns `None`, it calls `_recover_engine`. If recovery returns a proc, continue the loop with the recovered proc. If recovery returns `None`, stop.

- [ ] **Step 5: Run bridge tests**

Run:

```powershell
python -m unittest tests.test_bridge_supervisor -v
```

Expected: all bridge helper tests pass.

---

### Task 6: Strategy Docs and AGENTS Update

**Files:**
- Create: `strategies/avalon/level_1.md`
- Create: `strategies/avalon/level_2.md`
- Create: `strategies/avalon/level_3.md`
- Create: `strategies/avalon/level_4.md`
- Create: `strategies/avalon/level_5.md`
- Create: `strategies/texas_holdem/level_1.md`
- Create: `strategies/texas_holdem/level_2.md`
- Create: `strategies/texas_holdem/level_3.md`
- Create: `strategies/texas_holdem/level_4.md`
- Create: `strategies/texas_holdem/level_5.md`
- Create: `strategies/texas_holdem/styles/TAG.md`
- Create: `strategies/texas_holdem/styles/LAG.md`
- Create: `strategies/texas_holdem/styles/Rock.md`
- Create: `strategies/texas_holdem/styles/Maniac.md`
- Create: `strategies/texas_holdem/styles/Calling Station.md`
- Modify: `AGENTS.md`

- [ ] **Step 1: Create minimal strategy files**

Each strategy file must contain concrete guidance for the bot to read during initialization. Example for `strategies/avalon/level_3.md`:

```markdown
# Avalon Strategy Level 3

You understand the standard Avalon flow and should make decisions from public vote patterns, quest outcomes, and your private role knowledge.

- Blue players should avoid overclaiming certainty unless their role explains it.
- Red players should look useful, support plausible teams, and avoid coordinated voting that exposes the red team.
- Merlin should convert hidden knowledge into public reasons such as voting history and team composition.
- During discussion, ask pointed questions and record who avoids giving reasons.
```

Use the existing descriptions in `engine/bots/prompts.py` as source material, but keep each file short enough for bot initialization.

- [ ] **Step 2: Update AGENTS.md**

Rewrite the architecture and responsibility sections to say:

```markdown
Admin (Codex) activates players and submits decisions.
Bridge / Supervisor owns the engine process and restarts it from snapshots.
Engine owns rules, validation, hidden information, observations, and game results.
Bot subagents read rules and strategy docs during initialization and keep their own single-game memory.
```

Preserve the existing game startup instructions and file protocol where they remain accurate.

- [ ] **Step 3: Verify docs exist**

Run:

```powershell
Get-ChildItem -Recurse strategies | Select-Object FullName
```

Expected: all strategy files are listed.

---

### Task 7: Full Verification

**Files:**
- All modified files

- [ ] **Step 1: Run unit tests**

Run:

```powershell
python -m unittest discover -v
```

Expected: all tests pass.

- [ ] **Step 2: Run compile check**

Run:

```powershell
python -m compileall engine tests
```

Expected: compilation succeeds without syntax errors.

- [ ] **Step 3: Smoke-test core query observe through JSON-line protocol**

Run:

```powershell
'{"cmd":"init","players":["A","B","C","D","E"],"config":{"is_human":{"A":true}}}
{"cmd":"query","what":"pending_status"}' | python engine/core.py --game avalon
```

Expected: first line is `init_result`; second line is `info` with a `data.waiting_for` array.

- [ ] **Step 4: Record git absence**

Run:

```powershell
git status --short
```

Expected: command reports that `C:\GITHUB\acrpg` is not a git repository. Do not attempt a commit.
