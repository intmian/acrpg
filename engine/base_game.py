"""
BaseGame — 所有游戏的抽象基类。

每个游戏实现 init / handle / query / dump / load 五个方法。
引擎通过 handle() 提交玩家决策，通过 query() 获取展示所需信息。
"""

from abc import ABC, abstractmethod
from typing import Any


class BaseGame(ABC):
    """游戏基类。子类实现完整的游戏逻辑。"""

    # -------- 子类可用的辅助方法 --------

    @staticmethod
    def _action(player: str, action: str, public: dict, private: dict,
                legal: list, message: str = "", context: dict | None = None) -> dict:
        """构造单个 action_request。"""
        resp: dict[str, Any] = {
            "type": "action_request",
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

    @staticmethod
    def _parallel(requests: list[dict], message: str = "") -> dict:
        """构造并行的 action_requests（多个玩家同时决策）。"""
        return {
            "type": "action_requests",
            "requests": requests,
            "message": message,
        }

    @staticmethod
    def _broadcast(level: str, text: str, panels: dict | None = None) -> dict:
        """构造公告。level: public | private。"""
        resp: dict[str, Any] = {
            "type": "broadcast",
            "level": level,
            "message": text,
        }
        if panels:
            resp["panels"] = panels
        return resp

    @staticmethod
    def _human_info(player: str, role: str, side: str,
                    knowledge: dict, hand: Any = None) -> dict:
        """构造人类玩家身份告知。"""
        resp: dict[str, Any] = {
            "type": "human_info",
            "player": player,
            "role": role,
            "side": side,
            "knowledge": knowledge,
        }
        if hand is not None:
            resp["hand"] = hand
        return resp

    @staticmethod
    def _game_over(winner: str, result: dict) -> dict:
        """构造游戏结束消息。"""
        return {
            "type": "game_over",
            "winner": winner,
            "result": result,
        }

    @staticmethod
    def _ack(collected: list[str], waiting: list[str]) -> dict:
        """确认已收到决策，仍在等待其他玩家。"""
        return {
            "type": "ack",
            "collected": collected,
            "waiting_for": waiting,
        }

    @staticmethod
    def _error(message: str) -> dict:
        """返回错误。"""
        return {"type": "error", "message": message}

    @staticmethod
    def _info(data: Any = None, message: str = "") -> dict:
        """纯信息应答（如 query 结果）。"""
        resp: dict[str, Any] = {"type": "info"}
        if message:
            resp["message"] = message
        if data is not None:
            resp["data"] = data
        return resp

    # -------- 抽象接口 --------

    @abstractmethod
    def init(self, players: list[str], config: dict) -> dict:
        """
        初始化游戏。
        players: 玩家名列表（有序，座位顺序）
        config: 游戏参数（strategy, chaos, style 等，可选）
        返回：首个 action / broadcast / human_info / game_over
        """
        ...

    @abstractmethod
    def handle(self, player: str, decision: dict) -> dict:
        """
        处理玩家决策。
        player: 玩家名
        decision: 玩家提交的决策 dict（含 action 和 message 字段）
        返回：下一个 action / broadcast / ack / error / game_over
        """
        ...

    @abstractmethod
    def query(self, what: str, player: str | None = None) -> dict:
        """
        查询信息。
        what: "public_state" | "chat_log" | "vote_result" | "game_result" | "private_state"
        player: 查询 private_state 时指定玩家名
        返回：结构化数据（包裹在 _info 中）
        """
        ...

    @abstractmethod
    def dump(self) -> dict:
        """导出完整游戏状态为可序列化的 dict。"""
        ...

    @abstractmethod
    def load(self, data: dict) -> None:
        """从 dict 恢复游戏状态。"""
        ...
