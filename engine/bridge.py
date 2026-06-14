"""
Bridge — 通用协议适配层。

在引擎子进程（stdin/stdout JSON-Line）和 Claude（文件 I/O）之间做协议转换。
不构建 prompt、不 spawn agent、不与人类交互——那些是 Claude 的职责。

用法：
    python engine/bridge.py --game <name> --players <json> [--config <json>]
                            [--restore <path>] [--task-dir <dir>] [--timeout <sec>]

文件协议：
    bridge → Claude:  current_task.json  / current_tasks.json
                      latest_broadcast.json / human_infos.json / engine_error.json
    Claude → bridge:  bot_decision.json  / bot_decisions.json
"""

import argparse
import json
import os
import subprocess
import sys
import time
import tempfile
from pathlib import Path
from typing import Any

# 项目根目录
ENGINE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = ENGINE_DIR.parent

# ── 文件协议常量 ──────────────────────────────────────────
FILE_TASK = "current_task.json"
FILE_TASKS = "current_tasks.json"
FILE_BROADCAST = "latest_broadcast.json"
FILE_HUMAN_INFOS = "human_infos.json"
FILE_DECISION = "bot_decision.json"
FILE_DECISIONS = "bot_decisions.json"
FILE_ERROR = "engine_error.json"


# ══════════════════════════════════════════════════════════════════════════════
# CLI
# ══════════════════════════════════════════════════════════════════════════════

def parse_args() -> dict:
    p = argparse.ArgumentParser(
        description="Board Game Bridge — 引擎 ↔ Claude 协议适配层",
    )
    p.add_argument("--game", "-g", required=True,
                   help="游戏名 (avalon | texas_holdem)")
    p.add_argument("--players", "-p", default=None,
                   help='玩家名 JSON 数组，如 \'["Alice","Bob"]\'')
    p.add_argument("--players-file", default=None,
                   help="从 JSON 文件读取玩家名数组，避免 Windows shell 转义问题")
    p.add_argument("--config", "-c", default="{}",
                   help="游戏配置 JSON（strategies, chaos_values, styles, is_human 等）")
    p.add_argument("--config-file", default=None,
                   help="从 JSON 文件读取游戏配置，避免 Windows shell 转义问题")
    p.add_argument("--restore", "-r", default=None,
                   help="从快照文件恢复")
    p.add_argument("--task-dir", "-d", default=str(PROJECT_ROOT),
                   help=f"Bridge I/O 文件目录（默认: {PROJECT_ROOT}）")
    p.add_argument("--timeout", "-t", type=int, default=300,
                   help="Bot 决策超时秒数（默认: 300）")

    args = p.parse_args()

    if args.players_file:
        with open(args.players_file, "r", encoding="utf-8-sig") as f:
            players = json.load(f)
    elif args.players is not None:
        players = json.loads(args.players)
    else:
        p.error("必须提供 --players 或 --players-file")

    if args.config_file:
        with open(args.config_file, "r", encoding="utf-8-sig") as f:
            config = json.load(f)
    else:
        config = json.loads(args.config)

    return {
        "game_name": args.game,
        "players": players,
        "config": config,
        "restore_path": args.restore,
        "task_dir": args.task_dir,
        "timeout": args.timeout,
    }


# ══════════════════════════════════════════════════════════════════════════════
# 文件 I/O 辅助
# ══════════════════════════════════════════════════════════════════════════════

def _path(task_dir: str, filename: str) -> str:
    return os.path.join(task_dir, filename)


def _atomic_write(task_dir: str, filename: str, data: Any) -> None:
    """原子写入：先写临时文件再 rename，避免 Claude 读到半截 JSON。"""
    filepath = _path(task_dir, filename)
    tmp_fd, tmp_path = tempfile.mkstemp(dir=task_dir, prefix=f".{filename}.")
    try:
        with os.fdopen(tmp_fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, filepath)
    except Exception:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise


def _read_file(task_dir: str, filename: str) -> Any | None:
    """读取 JSON 文件，不存在则返回 None。"""
    filepath = _path(task_dir, filename)
    if not os.path.exists(filepath):
        return None
    with open(filepath, "r", encoding="utf-8-sig") as f:
        return json.load(f)


def _remove_file(task_dir: str, filename: str) -> None:
    """安全删除文件。"""
    filepath = _path(task_dir, filename)
    if os.path.exists(filepath):
        try:
            os.remove(filepath)
        except OSError:
            pass


# ── 写入快捷方式 ──────────────────────────────────────────

def _write_task(task_dir: str, req: dict) -> None:
    _remove_file(task_dir, FILE_TASKS)
    _atomic_write(task_dir, FILE_TASK, req)

def _write_tasks(task_dir: str, requests: list[dict]) -> None:
    _remove_file(task_dir, FILE_TASK)
    _atomic_write(task_dir, FILE_TASKS, requests)

def _write_broadcast(task_dir: str, bc: dict) -> None:
    _atomic_write(task_dir, FILE_BROADCAST, bc)

def _write_human_infos(task_dir: str, infos: list[dict]) -> None:
    _atomic_write(task_dir, FILE_HUMAN_INFOS, infos)

def _write_error(task_dir: str, err: dict) -> None:
    _atomic_write(task_dir, FILE_ERROR, err)


# ══════════════════════════════════════════════════════════════════════════════
# 引擎子进程管理
# ══════════════════════════════════════════════════════════════════════════════

def _start_engine(game_name: str, restore_path: str | None = None) -> subprocess.Popen:
    """启动 engine/core.py 子进程。"""
    core_path = ENGINE_DIR / "core.py"
    cmd = [sys.executable, str(core_path), "--game", game_name]
    if restore_path:
        cmd.extend(["--restore", restore_path])

    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        cwd=str(PROJECT_ROOT),
    )
    return proc


def _send(proc: subprocess.Popen, cmd: dict) -> None:
    """向引擎发送一条 JSON-Line 命令。"""
    line = json.dumps(cmd, ensure_ascii=False, separators=(",", ":"))
    proc.stdin.write(line + "\n")
    proc.stdin.flush()


def _recv(proc: subprocess.Popen) -> dict | None:
    """从引擎读取一条 JSON-Line 响应。"""
    line = proc.stdout.readline()
    if not line:
        return None
    return json.loads(line.strip())


def _terminate(proc: subprocess.Popen) -> None:
    """优雅关闭引擎。"""
    try:
        proc.stdin.close()
    except Exception:
        pass
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()


def _find_latest_snapshot(game_name: str,
                          snapshot_dir: Path = PROJECT_ROOT / ".snapshots") -> str | None:
    """查找指定游戏最新且可读取的快照。"""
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


def _query_engine(proc: subprocess.Popen, cmd: dict) -> dict | None:
    """发送一次 query 并读取对应响应。"""
    _send(proc, cmd)
    return _recv(proc)


def _action_request_from_observation(obs: dict) -> dict:
    """将 observe 响应转成 bridge 既有 task 文件格式。"""
    req = dict(obs)
    req["type"] = "action_request"
    return req


def _write_recovered_pending_tasks(task_dir: str, pending: dict,
                                   observations: dict[str, dict]) -> None:
    """把恢复后的 pending observations 写回 task 文件。"""
    waiting = pending.get("waiting_for", [])
    requests = [_action_request_from_observation(observations[name]) for name in waiting]
    if len(requests) == 1:
        _write_task(task_dir, requests[0])
    elif requests:
        _write_tasks(task_dir, requests)


def _recover_engine(game_name: str, task_dir: str
                    ) -> tuple[subprocess.Popen, dict, dict[str, dict]] | None:
    """从最新快照重启引擎，并查询恢复后的 pending observations。"""
    snapshot = _find_latest_snapshot(game_name)
    if snapshot is None:
        _write_error(task_dir, {"message": f"引擎崩溃，且找不到 {game_name} 的快照。"})
        return None

    print(f"[Bridge] 尝试从快照恢复引擎: {snapshot}")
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
    observations: dict[str, dict] = {}
    for player in pending.get("waiting_for", []):
        obs = _query_engine(proc, {"cmd": "query", "what": "observe", "player": player})
        if obs is None or obs.get("type") == "error":
            _write_error(task_dir, obs or {"message": f"恢复后查询 {player} 观察失败。"})
            _terminate(proc)
            return None
        observations[player] = obs

    _write_recovered_pending_tasks(task_dir, pending, observations)
    print("[Bridge] 引擎已从快照恢复。")
    return proc, pending, observations


def _process_recovered_pending(task_dir: str, timeout: int, proc: subprocess.Popen,
                               pending: dict, observations: dict[str, dict]) -> bool:
    """恢复后继续按现有 bridge 流程等待并提交 pending 决策。"""
    waiting = pending.get("waiting_for", [])
    requests = [_action_request_from_observation(observations[name]) for name in waiting]
    if len(requests) == 1:
        return _handle_action_request(task_dir, timeout, proc, requests[0])
    if requests:
        return _handle_action_requests(task_dir, timeout, proc, {"requests": requests})
    return False


# ══════════════════════════════════════════════════════════════════════════════
# 超时兜底
# ══════════════════════════════════════════════════════════════════════════════

def _default_decision(legal: list[dict]) -> dict:
    """返回第一个合法行动。"""
    if legal and isinstance(legal[0], dict) and "action" in legal[0]:
        act = legal[0]["action"]
        dec = {"action": act}
        if act == "nominate_team" and "size" in legal[0] and "players" in legal[0]:
            dec["team"] = list(legal[0]["players"])[:legal[0]["size"]]
        if act == "call" and "amount" in legal[0]:
            dec["amount"] = legal[0]["amount"]
        return dec
    return {"action": "pass"}


def _wait_for_decision(task_dir: str, timeout: int, legal: list[dict]) -> dict:
    """等待 Claude 写入 bot_decision.json。超时则返回兜底决策。"""
    _remove_file(task_dir, FILE_DECISION)
    waited = 0.0
    while not os.path.exists(_path(task_dir, FILE_DECISION)):
        time.sleep(0.5)
        waited += 0.5
        if waited > timeout:
            def_act = _default_decision(legal)
            print(f"[Bridge] 等待决策超时 ({timeout}s)，使用默认行动: {def_act.get('action', '?')}")
            return {"decision": def_act, "message": ""}

    try:
        data = _read_file(task_dir, FILE_DECISION)
        _remove_file(task_dir, FILE_DECISION)
        if data is None:
            def_act = _default_decision(legal)
            return {"decision": def_act, "message": ""}
        return data
    except (json.JSONDecodeError, IOError):
        _remove_file(task_dir, FILE_DECISION)
        def_act = _default_decision(legal)
        print(f"[Bridge] 决策文件损坏，使用默认行动: {def_act.get('action', '?')}")
        return {"decision": def_act, "message": ""}


def _wait_for_decisions(task_dir: str, timeout: int, tasks: list[dict]) -> list[dict]:
    """等待 Claude 写入 bot_decisions.json（并行决策数组）。"""
    _remove_file(task_dir, FILE_DECISIONS)
    waited = 0.0
    while not os.path.exists(_path(task_dir, FILE_DECISIONS)):
        time.sleep(0.5)
        waited += 0.5
        if waited > timeout:
            print(f"[Bridge] 等待并行决策超时 ({timeout}s)，使用默认行动。")
            return [
                {
                    "player": t["player"],
                    "decision": _default_decision(t.get("legal", [])),
                    "message": "",
                }
                for t in tasks
            ]

    try:
        data = _read_file(task_dir, FILE_DECISIONS)
        _remove_file(task_dir, FILE_DECISIONS)
        if isinstance(data, list):
            return data
        return [data] if data else []
    except (json.JSONDecodeError, IOError):
        _remove_file(task_dir, FILE_DECISIONS)
        return [
            {
                "player": t["player"],
                "decision": _default_decision(t.get("legal", [])),
                "message": "",
            }
            for t in tasks
        ]


def _find_decision(decisions: list[dict], player: str, index: int) -> dict | None:
    """按 player 名匹配决策，index 作为 fallback。"""
    for d in decisions:
        if d.get("player") == player:
            return d
    if 0 <= index < len(decisions):
        return decisions[index]
    return None


# ══════════════════════════════════════════════════════════════════════════════
# 响应处理器
# ══════════════════════════════════════════════════════════════════════════════

def process_response(task_dir: str, timeout: int, proc: subprocess.Popen,
                     resp: dict) -> bool:
    """
    递归分发引擎响应。返回 True 表示游戏结束，调用方应退出主循环。

    这是 bridge 的核心：识别响应类型 → 写文件 → 等决策 → submit → 递归处理下一个响应。
    """
    rtype = resp.get("type", "")

    if rtype in ("init_result", "hand_start"):
        return _handle_init_hand_start(task_dir, timeout, proc, resp)

    elif rtype == "transition":
        return _handle_transition(task_dir, timeout, proc, resp)

    elif rtype == "action_request":
        return _handle_action_request(task_dir, timeout, proc, resp)

    elif rtype == "action_requests":
        return _handle_action_requests(task_dir, timeout, proc, resp)

    elif rtype == "broadcast":
        _write_broadcast(task_dir, resp)
        return False

    elif rtype == "game_over":
        return _handle_game_over(task_dir, resp)

    elif rtype == "error":
        return _handle_error(task_dir, resp)

    elif rtype in ("ack", "info", "ready", "pong", "human_info"):
        # 被动响应，不暴露给 Claude
        return False

    elif rtype == "shutdown":
        return True

    else:
        print(f"[Bridge] 未识别的响应类型: {rtype}")
        return False


# ── init_result / hand_start ──────────────────────────────

def _handle_init_hand_start(task_dir: str, timeout: int, proc: subprocess.Popen,
                            resp: dict) -> bool:
    """处理游戏初始化和新手牌开始。"""
    # 写入 human_infos（如有）
    if "human_infos" in resp and resp["human_infos"]:
        _write_human_infos(task_dir, resp["human_infos"])

    # 写入 broadcast（如有，德州 hand_start 有，阿瓦隆 init_result 没有）
    if "broadcast" in resp:
        _write_broadcast(task_dir, resp["broadcast"])

    # 递归处理 next（第一个 action_request）
    if "next" in resp:
        return process_response(task_dir, timeout, proc, resp["next"])

    return False


# ── transition ────────────────────────────────────────────

def _handle_transition(task_dir: str, timeout: int, proc: subprocess.Popen,
                       resp: dict) -> bool:
    """处理 transition（broadcast + next）。"""
    if "broadcast" in resp:
        _write_broadcast(task_dir, resp["broadcast"])

    if "next" in resp:
        next_msg = resp["next"]
        # next 可能是 action_request, action_requests, hand_start, game_over
        return process_response(task_dir, timeout, proc, next_msg)

    return False


# ── action_request（单玩家顺序） ─────────────────────────

def _handle_action_request(task_dir: str, timeout: int, proc: subprocess.Popen,
                           req: dict) -> bool:
    """处理单玩家 action_request。写 task → 等决策 → submit → 返回 False（主循环继续驱动）。"""
    player = req["player"]
    legal = req.get("legal", [])

    # 1. 写入 task 文件
    _write_task(task_dir, req)

    # 2. 等待 Claude 的决策
    decision_data = _wait_for_decision(task_dir, timeout, legal)
    decision = decision_data.get("decision", {})
    message = decision_data.get("message", "")

    print(f"[Bridge] {player} → {decision.get('action', '?')} {message or ''}")

    # 3. Submit 到引擎
    _send(proc, {
        "cmd": "submit",
        "player": player,
        "decision": decision,
        "message": message,
    })

    # 4. 返回 False 让主循环读取引擎的下一响应（可能是 ack 或下一个 action）
    return False


# ── action_requests（多玩家并行） ─────────────────────────

def _handle_action_requests(task_dir: str, timeout: int, proc: subprocess.Popen,
                            resp: dict) -> bool:
    """处理并行 action_requests。写所有 task → 等所有决策 → 逐个 submit → 返回 False。"""
    requests: list[dict] = resp.get("requests", [])

    if not requests:
        return False

    # 1. 写入所有 task
    _write_tasks(task_dir, requests)

    # 2. 等待 Claude 写入所有决策
    decisions_data = _wait_for_decisions(task_dir, timeout, requests)

    # 3. 逐个 submit，所有中间 ack 在循环内消费，最后一个响应留给主循环
    for i, req in enumerate(requests):
        player = req["player"]
        legal = req.get("legal", [])

        dec_entry = _find_decision(decisions_data, player, i)
        if dec_entry is None:
            dec_entry = {
                "decision": _default_decision(legal),
                "message": "",
            }

        decision = dec_entry.get("decision", {})
        message = dec_entry.get("message", "")

        print(f"[Bridge] {player} → {decision.get('action', '?')} {message or ''}")

        _send(proc, {
            "cmd": "submit",
            "player": player,
            "decision": decision,
            "message": message,
        })

        if i < len(requests) - 1:
            # 消费中间的 ack
            ack = _recv(proc)
            if ack is None:
                _write_error(task_dir, {"message": "引擎在并行收集中退出"})
                return True
            # ack 不暴露给 Claude
        # 最后一个 submit 的响应由主循环 `_recv` 消费（避免递归）

    return False


# ── game_over / error ─────────────────────────────────────

def _handle_game_over(task_dir: str, resp: dict) -> bool:
    """写入最终结果，返回 True 表示退出。"""
    _remove_file(task_dir, FILE_TASK)
    _remove_file(task_dir, FILE_TASKS)
    _write_broadcast(task_dir, resp)
    print(f"[Bridge] 游戏结束! 胜者: {resp.get('winner', '?')}")
    return True


def _handle_error(task_dir: str, resp: dict) -> bool:
    """写入错误，返回 True 表示退出。"""
    _remove_file(task_dir, FILE_TASK)
    _remove_file(task_dir, FILE_TASKS)
    _write_error(task_dir, resp)
    print(f"[Bridge] 引擎错误: {resp.get('message', '?')}")
    return True


# ══════════════════════════════════════════════════════════════════════════════
# 主循环
# ══════════════════════════════════════════════════════════════════════════════

def run_bridge(cfg: dict) -> None:
    """Bridge 主入口。启动引擎 → init → 主循环。"""
    game_name = cfg["game_name"]
    players = cfg["players"]
    config = cfg["config"]
    restore_path = cfg["restore_path"]
    task_dir = cfg["task_dir"]
    timeout = cfg["timeout"]

    # 确保 task_dir 存在
    os.makedirs(task_dir, exist_ok=True)

    # 清理旧文件
    for fname in [FILE_TASK, FILE_TASKS, FILE_BROADCAST, FILE_HUMAN_INFOS,
                  FILE_DECISION, FILE_DECISIONS, FILE_ERROR]:
        _remove_file(task_dir, fname)

    # 启动引擎
    print(f"[Bridge] 启动引擎: {game_name}")
    proc = _start_engine(game_name, restore_path)

    # 如果是恢复，消费 ready 响应
    if restore_path:
        ready = _recv(proc)
        if ready is None:
            print("[Bridge] 引擎启动失败")
            _write_error(task_dir, {"message": "引擎启动失败"})
            return
        if ready.get("type") == "error":
            _handle_error(task_dir, ready)
            return
        print(f"[Bridge] 从快照恢复: {restore_path}")

    # 如果不是恢复，发送 init
    if not restore_path:
        print(f"[Bridge] 初始化游戏: {len(players)} 名玩家")
        _send(proc, {
            "cmd": "init",
            "game": game_name,
            "players": players,
            "config": config,
        })

    # 主循环
    should_exit = False
    while not should_exit:
        resp = _recv(proc)
        if resp is None:
            print("[Bridge] 引擎进程意外退出")
            recovered = _recover_engine(game_name, task_dir)
            if recovered is None:
                break
            proc, pending, observations = recovered
            should_exit = _process_recovered_pending(
                task_dir, timeout, proc, pending, observations
            )
            continue
        should_exit = process_response(task_dir, timeout, proc, resp)

    # 清理
    _terminate(proc)
    print("[Bridge] 引擎已关闭。")


def main():
    cfg = parse_args()
    run_bridge(cfg)


if __name__ == "__main__":
    main()
