"""
Game Engine — 守护进程式引擎内核。

通过 stdin/stdout JSON-Line 协议与管理员(Claude)通信。
加载游戏模块，管理状态、处理决策、输出任务。

用法：
    python engine/core.py --game avalon
    python engine/core.py --game texas_holdem [--restore snapshot.json]
"""

import sys
import json
import os
import time
import importlib
import argparse
from pathlib import Path

# 确保项目根目录在 path 中（用于直接运行 python engine/core.py）
ENGINE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = str(ENGINE_DIR.parent)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from engine.base_game import BaseGame

SNAPSHOT_DIR = Path(PROJECT_ROOT) / ".snapshots"


def load_game_class(game_name: str) -> type[BaseGame]:
    """动态加载游戏类。"""
    module_name = f"engine.games.{game_name}"
    try:
        mod = importlib.import_module(module_name)
    except ImportError as e:
        raise ImportError(
            f"无法加载游戏模块 '{module_name}'。\n"
            f"请确保 engine/games/{game_name}.py 存在且定义了 Game 类。\n"
            f"原始错误: {e}"
        ) from e

    # 查找 BaseGame 子类
    for attr in dir(mod):
        obj = getattr(mod, attr)
        if (isinstance(obj, type) and
                issubclass(obj, BaseGame) and
                obj is not BaseGame):
            return obj

    raise ImportError(
        f"在模块 '{module_name}' 中找不到 BaseGame 子类。"
        f"请确保定义了 class Game(BaseGame): ..."
    )


class EngineSession:
    """引擎会话：持有游戏实例并处理协议命令。"""

    def __init__(self, game_name: str):
        self.game_name = game_name
        self.game_class = load_game_class(game_name)
        self.game: BaseGame | None = None

    def save_snapshot(self) -> str:
        """保存状态快照到文件，返回路径（只保留最新一个）。"""
        if self.game is None:
            return ""
        SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        filename = f"snapshot_{self.game_name}_{timestamp}.json"
        path = SNAPSHOT_DIR / filename

        # 删除旧快照，只保留最新一个
        for old in SNAPSHOT_DIR.glob(f"snapshot_{self.game_name}_*.json"):
            try:
                old.unlink()
            except OSError:
                pass

        payload = {
            "game": self.game_name,
            "timestamp": timestamp,
            "state": self.game.dump(),
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        return str(path)

    def restore(self, restore_path: str) -> dict:
        """从快照恢复游戏状态。"""
        with open(restore_path, "r", encoding="utf-8") as f:
            payload = json.load(f)

        if payload["game"] != self.game_name:
            return {
                "type": "error",
                "message": f"快照游戏 '{payload['game']}' 与 --game '{self.game_name}' 不匹配",
            }

        self.game = self.game_class()
        try:
            self.game.load(payload["state"])
        except Exception as e:
            self.game = None
            return {"type": "error", "message": f"恢复快照失败: {e}"}

        return {
            "type": "ready",
            "game": self.game_name,
            "restored": True,
            "message": "游戏已从快照恢复。使用 query 查看当前状态。",
        }

    def dispatch(self, cmd: dict) -> dict | None:
        """分派命令到对应处理逻辑。"""
        action = cmd.get("cmd")

        if action == "init":
            return self._handle_init(cmd)
        elif action == "submit":
            return self._handle_submit(cmd)
        elif action == "query":
            return self._handle_query(cmd)
        elif action == "ping":
            return {"type": "pong"}
        elif action == "shutdown":
            return self._handle_shutdown()
        else:
            return {
                "type": "error",
                "message": f"未知命令: {action}。支持: init, submit, query, ping, shutdown"
            }

    def _handle_init(self, cmd: dict) -> dict:
        if self.game is not None:
            return {"type": "error", "message": "游戏已经初始化。"}

        self.game = self.game_class()
        players = cmd.get("players", [])
        config = cmd.get("config", {})

        try:
            result = self.game.init(players, config)
        except Exception as e:
            self.game = None
            return {"type": "error", "message": f"初始化失败: {e}"}

        self.save_snapshot()
        return result

    def _handle_submit(self, cmd: dict) -> dict:
        if self.game is None:
            return {"type": "error", "message": "游戏尚未初始化，请先发送 init。"}

        player = cmd.get("player", "")
        decision_raw = cmd.get("decision", {})
        message = cmd.get("message", "")

        decision = dict(decision_raw) if decision_raw else {}
        if message:
            decision["message"] = message

        try:
            result = self.game.handle(player, decision)
        except Exception as e:
            return {"type": "error", "message": f"处理决策失败: {e}"}

        self.save_snapshot()
        return result

    def _handle_query(self, cmd: dict) -> dict:
        if self.game is None:
            return {"type": "error", "message": "游戏尚未初始化。"}

        what = cmd.get("what", "public_state")
        player = cmd.get("player")
        try:
            return self.game.query(what, player=player)
        except Exception as e:
            return {"type": "error", "message": f"查询失败: {e}"}

    def _handle_shutdown(self) -> dict | None:
        if self.game is not None:
            self.save_snapshot()
        return {"type": "shutdown", "message": "引擎已关闭。"}


def write_response(obj: dict) -> None:
    """将响应写入 stdout（一行 JSON）。"""
    line = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    sys.stdout.write(line + "\n")
    sys.stdout.flush()


def read_command() -> dict | None:
    """从 stdin 读取一行 JSON 命令。EOF 时返回 None。"""
    line = sys.stdin.readline()
    if not line:
        return None
    line = line.strip()
    if not line:
        return None
    try:
        return json.loads(line)
    except json.JSONDecodeError as e:
        write_response({"type": "error", "message": f"JSON 解析错误: {e}"})
        return None


def run_engine(game_name: str, restore_path: str | None = None) -> None:
    """引擎主循环。"""
    session = EngineSession(game_name)

    # 从快照恢复
    if restore_path:
        resp = session.restore(restore_path)
        write_response(resp)
        if resp.get("type") == "error":
            return

    # 主循环
    while True:
        cmd = read_command()
        if cmd is None:  # EOF
            break

        response = session.dispatch(cmd)
        if response is not None:
            write_response(response)

        if cmd.get("cmd") == "shutdown":
            break


def main():
    parser = argparse.ArgumentParser(description="Board Game Engine")
    parser.add_argument("--game", "-g", required=True,
                        help="游戏名 (avalon | texas_holdem)")
    parser.add_argument("--restore", "-r", default=None,
                        help="从快照文件恢复")
    args = parser.parse_args()

    run_engine(args.game, args.restore)


if __name__ == "__main__":
    main()
