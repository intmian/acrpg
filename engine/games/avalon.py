"""
阿瓦隆 (Avalon) — 隐藏身份社交推理游戏。

5-10 人。蓝方(好人) vs 红方(坏人)。
"""

import random
import copy
from engine.base_game import BaseGame

# ______________________________________________________________________________
# 角色配置表
# ______________________________________________________________________________

ROLE_CONFIG = {
    5: {
        "blue": ["merlin", "percival", "loyal_servant"],
        "red": ["morgana", "assassin"],
        "quest_sizes": [2, 3, 2, 3, 3],
        "protected_quest": None,
    },
    6: {
        "blue": ["merlin", "percival", "loyal_servant", "loyal_servant"],
        "red": ["morgana", "assassin"],
        "quest_sizes": [2, 3, 4, 3, 4],
        "protected_quest": None,
    },
    7: {
        "blue": ["merlin", "percival", "loyal_servant", "loyal_servant"],
        "red": ["morgana", "assassin", "oberon"],
        "quest_sizes": [2, 3, 3, 4, 4],
        "protected_quest": 4,
    },
    8: {
        "blue": ["merlin", "percival", "loyal_servant", "loyal_servant", "loyal_servant"],
        "red": ["morgana", "assassin", "minion"],
        "quest_sizes": [3, 4, 4, 5, 5],
        "protected_quest": 4,
    },
    9: {
        "blue": ["merlin", "percival", "loyal_servant", "loyal_servant", "loyal_servant", "loyal_servant"],
        "red": ["morgana", "assassin", "mordred"],
        "quest_sizes": [3, 4, 4, 5, 5],
        "protected_quest": 4,
    },
    10: {
        "blue": ["merlin", "percival", "loyal_servant", "loyal_servant", "loyal_servant", "loyal_servant"],
        "red": ["morgana", "assassin", "mordred", "oberon"],
        "quest_sizes": [3, 4, 4, 5, 5],
        "protected_quest": 4,
    },
}

ROLE_NAMES = {
    "merlin": "梅林",
    "percival": "帕西瓦尔",
    "loyal_servant": "忠臣",
    "morgana": "莫甘娜",
    "assassin": "刺客",
    "mordred": "莫德雷德",
    "oberon": "奥伯伦",
    "minion": "爪牙",
}

RED_ROLES = {"morgana", "assassin", "mordred", "oberon", "minion"}
BLUE_ROLES = {"merlin", "percival", "loyal_servant"}


class Game(BaseGame):
    """阿瓦隆游戏引擎。"""

    def __init__(self):
        # 基础参数
        self.num_players = 0
        self.players: list[str] = []
        self.player_roles: dict[str, str] = {}       # name → role_key
        self.player_sides: dict[str, str] = {}       # name → "blue"|"red"
        self.config = {}

        # 配置（根据人数查表）
        self.quest_sizes: list[int] = []
        self.protected_quest: int | None = None

        # 游戏进程
        self.phase = "setup"
        self.round = 1           # 第几轮任务 (1-5)
        self.attempt = 1         # 本轮第几次组队尝试
        self.leader_idx = 0
        self.reject_count = 0    # 连续否决计数
        self.current_team: list[str] = []
        self.score = {"blue": 0, "red": 0}

        # 历史
        self.quest_history: list[dict] = []
        self.chat_log: list[dict] = []
        self.vote_history: list[dict] = []

        # 决策收集
        self._pending_action = ""
        self._pending_players: list[str] = []
        self._pending_decisions: dict[str, dict] = {}
        self._discuss_queue: list[str] = []
        self._discuss_index = 0

    # __________________________________________________________________________
    # init — 初始化游戏
    # __________________________________________________________________________

    def init(self, players: list[str], config: dict) -> dict:
        n = len(players)
        if n not in ROLE_CONFIG:
            return self._error(f"阿瓦隆支持 5-10 人，当前 {n} 人不支持。")

        self.num_players = n
        self.players = list(players)
        self.config = config

        cfg = ROLE_CONFIG[n]
        self.quest_sizes = list(cfg["quest_sizes"])
        self.protected_quest = cfg["protected_quest"]

        # 随机分配角色
        roles_bag = list(cfg["blue"]) + list(cfg["red"])
        random.shuffle(roles_bag)

        for i, name in enumerate(self.players):
            role = roles_bag[i]
            self.player_roles[name] = role
            self.player_sides[name] = "blue" if role in BLUE_ROLES else "red"

        # 随机起始队长
        self.leader_idx = random.randrange(n)

        # 进入夜晚 → 计算知识，直接进入组队
        self.phase = "team_building"
        self._pending_action = "nominate_team"
        self._pending_players = [self.players[self.leader_idx]]
        self._pending_decisions = {}

        return self._make_parallel_human_info()

    def _make_parallel_human_info(self) -> dict:
        """生成人类玩家身份告知 + 首个 action_request。"""
        human_infos = []
        for name in self.players:
            is_human = (
                self.config.get("is_human", {}).get(name, False)
                or self.config.get("humans", {}).get(name, False)
            )
            if is_human:
                human_infos.append(
                    self._human_info(
                        player=name,
                        role=ROLE_NAMES[self.player_roles[name]],
                        side=self.player_sides[name],
                        knowledge=self._night_knowledge(name),
                    )
                )

        captain = self.players[self.leader_idx]
        action = self._action(
            player=captain,
            action="nominate_team",
            public=self._public_state(),
            private=self._private_state(captain),
            legal=self._legal_actions(captain),
            message=f"你是本轮的队长，请提名 {self.quest_sizes[0]} 名玩家组成任务队伍。",
        )

        result: dict = {
            "type": "init_result",
            "human_infos": human_infos,
            "next": action,
        }
        return result

    # __________________________________________________________________________
    # handle — 处理玩家决策
    # __________________________________________________________________________

    def handle(self, player: str, decision: dict) -> dict:
        """接收一个玩家的决策，推进游戏状态。"""
        if player not in self.players:
            return self._error(f"未知玩家: {player}")

        if player not in self._pending_players:
            return self._error(f"当前不需要 {player} 的决策（阶段: {self._pending_action}）")

        # 验证
        err = self._validate(player, decision)
        if err:
            return self._error(err)

        # 存储决策 + message
        self._pending_decisions[player] = decision
        msg = decision.get("message", "")
        if msg:
            self.chat_log.append({
                "round": self.round,
                "phase": self.phase,
                "player": player,
                "message": msg,
            })

        if len(self._pending_decisions) < len(self._pending_players):
            return self._ack(
                collected=list(self._pending_decisions.keys()),
                waiting=[p for p in self._pending_players if p not in self._pending_decisions],
            )

        # 所有决策齐了 → 处理
        return self._advance()

    # __________________________________________________________________________
    # _advance — 阶段推进逻辑
    # __________________________________________________________________________

    def _advance(self) -> dict:
        """根据当前 _pending_action 处理收集到的决策，推进到下一阶段。"""
        action = self._pending_action
        decisions = dict(self._pending_decisions)  # 必须在清空前保存
        pending_players = list(self._pending_players)  # 同样保存
        self._pending_decisions.clear()
        self._pending_players.clear()
        self._pending_action = ""

        if action == "nominate_team":
            return self._process_nomination(decisions)
        elif action == "discuss":
            return self._process_discussion()
        elif action == "vote_team":
            return self._process_votes(decisions)
        elif action == "quest_card":
            return self._process_quest(decisions)
        elif action == "assassinate":
            return self._process_assassination(decisions, pending_players)
        else:
            return self._error(f"内部错误：未知等待阶段 {action}")

    # --- 提名处理 ---

    def _process_nomination(self, decisions: dict) -> dict:
        captain = self.players[self.leader_idx]
        dec = decisions.get(captain, {})
        team = dec.get("team", [])

        # 验证队伍
        size = self.quest_sizes[self.round - 1]
        if len(team) != size:
            return self._error(f"队伍人数必须为 {size}，你提名了 {len(team)} 人。")
        for p in team:
            if p not in self.players:
                return self._error(f"未知玩家: {p}")

        self.current_team = list(team)

        # 公告提名
        broadcast = self._broadcast(
            level="public",
            text=f"第{self.round}轮 — {captain}(队长) 提名队伍: [{', '.join(team)}]",
            panels={
                "round": self.round,
                "attempt": self.attempt,
                "leader": captain,
                "team": team,
                "quest_size": size,
            },
        )

        # 可选讨论阶段
        self.phase = "discussion"
        self._discuss_queue = list(self.players)
        self._discuss_index = 0
        self._pending_action = "discuss"
        self._pending_players = list(self.players)
        self._pending_decisions = {}

        discuss_requests = []
        for name in self.players:
            discuss_requests.append(
                self._action(
                    player=name,
                    action="discuss",
                    public=self._public_state(),
                    private=self._private_state(name),
                    legal=[{"action": "speak", "message": "自由发言"}, {"action": "pass", "message": "跳过"}],
                    message="自由讨论时间。你可以发言或跳过。",
                )
            )

        # 先发 broadcast，再把 action_requests 包在里面
        result: dict = {
            "type": "transition",
            "broadcast": broadcast,
            "next": self._parallel(discuss_requests, message="自由讨论"),
        }
        return result

    # --- 讨论处理 ---

    def _process_discussion(self) -> dict:
        """讨论结束 → 进入投票。"""
        self.phase = "voting"
        self._pending_action = "vote_team"
        self._pending_players = list(self.players)
        self._pending_decisions = {}

        vote_requests = []
        for name in self.players:
            vote_requests.append(
                self._action(
                    player=name,
                    action="vote_team",
                    public=self._public_state(),
                    private=self._private_state(name),
                    legal=[{"action": "approve"}, {"action": "reject"}],
                    message=f"请对当前队伍 [{', '.join(self.current_team)}] 投票: approve 或 reject。",
                )
            )

        return self._parallel(vote_requests, message="全体投票")

    # --- 投票处理 ---

    def _process_votes(self, decisions: dict) -> dict:
        approves = 0
        rejects = 0
        vote_record: dict[str, str] = {}
        for name in self.players:
            v = decisions.get(name, {}).get("action", "reject")
            vote_record[name] = v
            if v == "approve":
                approves += 1
            else:
                rejects += 1

        self.vote_history.append({
            "round": self.round,
            "attempt": self.attempt,
            "team": list(self.current_team),
            "votes": dict(vote_record),
        })

        vote_panel = {
            "approve_count": approves,
            "reject_count": rejects,
            "approve_players": [n for n, v in vote_record.items() if v == "approve"],
            "reject_players": [n for n, v in vote_record.items() if v == "reject"],
        }

        if approves > rejects:
            # 通过 → 进入任务
            self.phase = "quest"
            self.attempt = 1
            self.reject_count = 0
            self._pending_action = "quest_card"
            self._pending_players = list(self.current_team)
            self._pending_decisions = {}

            quest_requests = []
            for name in self.current_team:
                side = self.player_sides[name]
                if side == "blue":
                    legal = [{"action": "success"}]
                    msg = "你是蓝方队员，必须出成功。请出牌。"
                else:
                    legal = [{"action": "success"}, {"action": "fail"}]
                    msg = "你是红方队员，可以出成功或失败。请出牌。"

                quest_requests.append(
                    self._action(
                        player=name,
                        action="quest_card",
                        public=self._public_state(),
                        private=self._private_state(name),
                        legal=legal,
                        message=msg,
                    )
                )

            broadcast = self._broadcast(
                level="public",
                text=f"投票通过 ({approves}:{rejects})！队伍 [{', '.join(self.current_team)}] 出发执行任务。",
                panels={"vote": vote_panel},
            )

            result: dict = {
                "type": "transition",
                "broadcast": broadcast,
                "next": self._parallel(quest_requests, message="任务执行"),
            }
            return result

        else:
            # 否决
            self.reject_count += 1
            self.attempt += 1

            if self.reject_count >= 5:
                # 红方直接获胜
                self.phase = "game_over"
                return self._game_over("red", self._final_result({
                    "reason": "连续5次否决",
                    "score": dict(self.score),
                }))

            # 队长传给下一位
            self.leader_idx = (self.leader_idx + 1) % self.num_players
            self.phase = "team_building"
            self._pending_action = "nominate_team"
            self._pending_players = [self.players[self.leader_idx]]

            cap = self.players[self.leader_idx]
            size = self.quest_sizes[self.round - 1]

            broadcast = self._broadcast(
                level="public",
                text=f"投票否决 ({approves}:{rejects})。队长传给 {cap}（第{self.attempt}次尝试）。",
                panels={"vote": vote_panel, "reject_count": self.reject_count},
            )

            next_action = self._action(
                player=cap,
                action="nominate_team",
                public=self._public_state(),
                private=self._private_state(cap),
                legal=self._legal_actions(cap),
                message=f"你是新队长，请提名 {size} 名玩家组成任务队伍（第{self.attempt}次尝试）。",
            )

            result = {
                "type": "transition",
                "broadcast": broadcast,
                "next": next_action,
            }
            return result

    # --- 任务处理 ---

    def _process_quest(self, decisions: dict) -> dict:
        fails = 0
        for name in self.current_team:
            card = decisions.get(name, {}).get("action", "success")
            if card == "fail":
                fails += 1

        protected = (self.protected_quest is not None and self.round == self.protected_quest)
        fail_threshold = 2 if protected else 1

        success = fails < fail_threshold

        self.quest_history.append({
            "round": self.round,
            "team": list(self.current_team),
            "success": success,
            "fail_count": fails,
        })

        if success:
            self.score["blue"] += 1
        else:
            self.score["red"] += 1

        # 公布结果
        markers = "🔵" if success else "🔴"
        result_text = f"第{self.round}轮任务: {markers} {'成功' if success else '失败'}（{fails} 张失败票）"

        broadcast = self._broadcast(
            level="public",
            text=result_text,
            panels={
                "score": dict(self.score),
                "quest_result": {"round": self.round, "success": success, "fail_count": fails},
            },
        )

        # 检查是否结束
        if self.score["red"] >= 3:
            self.phase = "game_over"
            return self._compose(broadcast, self._game_over("red", self._final_result({
                "reason": "红方完成3个任务",
                "score": dict(self.score),
            })))

        if self.score["blue"] >= 3:
            # 进入刺杀阶段
            assassin = None
            for name, role in self.player_roles.items():
                if role == "assassin":
                    assassin = name
                    break

            if assassin is None:
                return self._compose(broadcast, self._error("没有刺客！"))

            self.phase = "assassination"
            self._pending_action = "assassinate"
            self._pending_players = [assassin]

            legal = [{"action": "assassinate", "target": name}
                     for name in self.players
                     if self.player_sides[name] == "blue"]

            action = self._action(
                player=assassin,
                action="assassinate",
                public=self._public_state(),
                private=self._private_state(assassin),
                legal=legal,
                message="蓝方已完成3个任务！你是刺客，请指认梅林。",
            )

            return self._compose(broadcast, action)

        # 继续下一轮
        self.round += 1
        self.leader_idx = (self.leader_idx + 1) % self.num_players
        self.phase = "team_building"
        self._pending_action = "nominate_team"
        self._pending_players = [self.players[self.leader_idx]]

        cap = self.players[self.leader_idx]
        size = self.quest_sizes[self.round - 1]
        self.current_team = []

        action = self._action(
            player=cap,
            action="nominate_team",
            public=self._public_state(),
            private=self._private_state(cap),
            legal=self._legal_actions(cap),
            message=f"第{self.round}轮开始。你是队长，请提名 {size} 名玩家组成任务队伍。",
        )

        return self._compose(broadcast, action)

    # --- 刺杀处理 ---

    def _process_assassination(self, decisions: dict, pending_players: list) -> dict:
        assassin_name = pending_players[0]
        target = decisions.get(assassin_name, {}).get("target", "")

        is_merlin = self.player_roles.get(target) == "merlin"

        if is_merlin:
            winner = "red"
            reason = f"刺客 {assassin_name} 刺杀 {target}（梅林）成功！红方翻盘！"
        else:
            winner = "blue"
            reason = f"刺客 {assassin_name} 刺杀 {target}（不是梅林）失败。蓝方获胜！"

        self.phase = "game_over"

        return self._game_over(winner, self._final_result({
            "reason": reason,
            "assassin": assassin_name,
            "target": target,
            "was_merlin": is_merlin,
            "score": dict(self.score),
            "roles": {name: ROLE_NAMES[role] for name, role in self.player_roles.items()},
        }))

    # __________________________________________________________________________
    # _validate — 验证决策合法性
    # __________________________________________________________________________

    def _validate(self, player: str, decision: dict) -> str | None:
        action = decision.get("action", "")

        if self._pending_action == "nominate_team":
            if action != "nominate_team":
                return f"当前阶段需要 nominate_team，收到: {action}"
            team = decision.get("team", [])
            size = self.quest_sizes[self.round - 1]
            if len(team) != size:
                return f"队伍人数必须为 {size}"
            for p in team:
                if p not in self.players:
                    return f"未知玩家: {p}"

        elif self._pending_action == "discuss":
            if action not in ("speak", "pass"):
                return f"discuss 阶段只允许 speak 或 pass"

        elif self._pending_action == "vote_team":
            if action not in ("approve", "reject"):
                return f"vote_team 只允许 approve 或 reject"

        elif self._pending_action == "quest_card":
            if action not in ("success", "fail"):
                return f"quest_card 只允许 success 或 fail"
            if self.player_sides[player] == "blue" and action == "fail":
                return "蓝方玩家必须出 success"

        elif self._pending_action == "assassinate":
            if action != "assassinate":
                return f"当前阶段需要 assassinate，收到: {action}"
            target = decision.get("target", "")
            if target not in self.players:
                return f"未知目标: {target}"
            if self.player_sides[target] != "blue":
                return f"只能指认蓝方玩家"

        return None  # 合法

    # __________________________________________________________________________
    # _public_state / _private_state — 信息视图
    # __________________________________________________________________________

    def _public_state(self) -> dict:
        return {
            "round": self.round,
            "phase": self.phase,
            "attempt": self.attempt,
            "score": dict(self.score),
            "quest_sizes": self.quest_sizes,
            "protected_quest": self.protected_quest,
            "reject_count": self.reject_count,
            "max_rejects": 5,
            "current_team": list(self.current_team) if self.current_team else None,
            "leader": self.players[self.leader_idx] if self.leader_idx < len(self.players) else None,
            "players": list(self.players),
            "quest_history": list(self.quest_history),
            "vote_history_summary": [
                {
                    "round": vh["round"],
                    "attempt": vh["attempt"],
                    "team": vh["team"],
                    "approve_count": sum(1 for v in vh["votes"].values() if v == "approve"),
                    "reject_count": sum(1 for v in vh["votes"].values() if v == "reject"),
                }
                for vh in self.vote_history
            ],
            "chat_log": list(self.chat_log),
        }

    def _private_state(self, player: str) -> dict:
        return {
            "role": ROLE_NAMES[self.player_roles[player]],
            "role_key": self.player_roles[player],
            "side": self.player_sides[player],
            "knowledge": self._night_knowledge(player),
        }

    def _night_knowledge(self, player: str) -> dict:
        """计算玩家的夜晚知识。"""
        role = self.player_roles[player]
        knowledge: dict[str, list[str]] = {}

        if role == "merlin":
            # 看到除莫德雷德外的所有红方
            seen = []
            for name, r in self.player_roles.items():
                if r in RED_ROLES and r != "mordred":
                    seen.append(name)
            knowledge["red_players"] = seen
            knowledge["note"] = "可能还有你看不到的红方（莫德雷德）"

        elif role == "percival":
            # 看到梅林和莫甘娜，分不清
            two = []
            for name, r in self.player_roles.items():
                if r in ("merlin", "morgana"):
                    two.append(name)
            knowledge["merlin_or_morgana"] = two
            knowledge["note"] = "这两人中一个是梅林，一个是莫甘娜，你分不清谁是谁"

        elif role in ("morgana", "assassin", "mordred", "minion"):
            # 看到除奥伯伦外的所有红方
            seen = []
            has_oberon = False
            for name, r in self.player_roles.items():
                if r in RED_ROLES and r != "oberon":
                    if name != player:
                        seen.append(name)
                if r == "oberon":
                    has_oberon = True
            knowledge["fellow_red"] = seen
            if has_oberon:
                knowledge["note"] = "奥伯伦也是红方，但你们互相不知道对方"

        elif role == "oberon":
            knowledge["note"] = "你是红方（奥伯伦），但你不知道其他红方是谁，他们也不知道你。"

        elif role == "loyal_servant":
            knowledge["note"] = "你是忠臣，无特殊视野。"

        # 所有红方（含奥伯伦）不被告知其他红方同伙
        return knowledge

    def _legal_actions(self, player: str) -> list[dict]:
        """返回玩家当前可用的合法行动列表。"""
        if self._pending_action == "nominate_team":
            size = self.quest_sizes[self.round - 1]
            return [{"action": "nominate_team", "size": size, "players": list(self.players)}]
        return []

    def _pending_status(self) -> dict:
        """返回当前等待决策的玩家，不包含任何玩家私有信息。"""
        waiting = [p for p in self._pending_players if p not in self._pending_decisions]
        return {
            "pending_action": self._pending_action,
            "waiting_for": waiting,
            "collected": list(self._pending_decisions.keys()),
            "parallel": len(waiting) > 1,
        }

    def _observe(self, player: str) -> dict:
        """重建单个待行动玩家的当前可见观察。"""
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
                player,
                action,
                public,
                private,
                self._legal_actions(player),
                f"你是本轮的队长，请提名 {size} 名玩家组成任务队伍。",
            )

        if action == "discuss":
            return self._observation(
                player,
                action,
                public,
                private,
                [{"action": "speak", "message": "自由发言"}, {"action": "pass", "message": "跳过"}],
                "自由讨论时间。你可以发言或跳过。",
            )

        if action == "vote_team":
            return self._observation(
                player,
                action,
                public,
                private,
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
            legal = [
                {"action": "assassinate", "target": name}
                for name in self.players
                if self.player_sides[name] == "blue"
            ]
            return self._observation(
                player,
                action,
                public,
                private,
                legal,
                "蓝方已完成3个任务！你是刺客，请指认梅林。",
            )

        return self._error(f"内部错误：未知等待阶段 {action}")

    # __________________________________________________________________________
    # query
    # __________________________________________________________________________

    def query(self, what: str, player: str | None = None) -> dict:
        if what == "public_state":
            return self._info(self._public_state())
        elif what == "private_state":
            if player:
                return self._info(self._private_state(player))
            return self._error("private_state 需要指定 player")
        elif what == "chat_log":
            return self._info(self.chat_log)
        elif what == "vote_detail":
            return self._info(self.vote_history)
        elif what == "game_result":
            if self.phase == "game_over":
                return self._info({
                    "roles": {name: ROLE_NAMES[role] for name, role in self.player_roles.items()},
                    "score": dict(self.score),
                    "quest_history": self.quest_history,
                })
            return self._error("游戏尚未结束")
        elif what == "pending_status":
            return self._info(self._pending_status())
        elif what == "observe":
            if player:
                return self._observe(player)
            return self._error("observe 需要指定 player")
        return self._error(f"未知查询: {what}")

    # __________________________________________________________________________
    # dump / load
    # __________________________________________________________________________

    def dump(self) -> dict:
        return {
            "num_players": self.num_players,
            "players": list(self.players),
            "player_roles": dict(self.player_roles),
            "player_sides": dict(self.player_sides),
            "config": dict(self.config),
            "quest_sizes": list(self.quest_sizes),
            "protected_quest": self.protected_quest,
            "phase": self.phase,
            "round": self.round,
            "attempt": self.attempt,
            "leader_idx": self.leader_idx,
            "reject_count": self.reject_count,
            "current_team": list(self.current_team),
            "score": dict(self.score),
            "quest_history": copy.deepcopy(self.quest_history),
            "chat_log": copy.deepcopy(self.chat_log),
            "vote_history": copy.deepcopy(self.vote_history),
            "_pending_action": self._pending_action,
            "_pending_players": list(self._pending_players),
            "_pending_decisions": copy.deepcopy(self._pending_decisions),
            "_discuss_queue": list(self._discuss_queue),
            "_discuss_index": self._discuss_index,
        }

    def load(self, data: dict) -> None:
        self.num_players = data["num_players"]
        self.players = list(data["players"])
        self.player_roles = dict(data["player_roles"])
        self.player_sides = dict(data["player_sides"])
        self.config = dict(data.get("config", {}))
        self.quest_sizes = list(data["quest_sizes"])
        self.protected_quest = data["protected_quest"]
        self.phase = data["phase"]
        self.round = data["round"]
        self.attempt = data["attempt"]
        self.leader_idx = data["leader_idx"]
        self.reject_count = data["reject_count"]
        self.current_team = list(data["current_team"])
        self.score = dict(data["score"])
        self.quest_history = copy.deepcopy(data["quest_history"])
        self.chat_log = copy.deepcopy(data["chat_log"])
        self.vote_history = copy.deepcopy(data["vote_history"])
        self._pending_action = data["_pending_action"]
        self._pending_players = list(data["_pending_players"])
        self._pending_decisions = copy.deepcopy(data["_pending_decisions"])
        self._discuss_queue = list(data.get("_discuss_queue", []))
        self._discuss_index = data.get("_discuss_index", 0)

    # __________________________________________________________________________
    # 辅助
    # __________________________________________________________________________

    def _compose(self, broadcast: dict, next_msg: dict) -> dict:
        """组合 broadcast 和下一个 action/game_over。"""
        return {"type": "transition", "broadcast": broadcast, "next": next_msg}

    def _final_result(self, extra: dict) -> dict:
        """生成包含完整揭示信息的终局结果。"""
        result = dict(extra)
        result.setdefault("score", dict(self.score))
        result["roles"] = {name: ROLE_NAMES[role] for name, role in self.player_roles.items()}
        result["quest_history"] = copy.deepcopy(self.quest_history)
        result["vote_history"] = copy.deepcopy(self.vote_history)
        return result


def json_dump(obj) -> str:
    import json
    return json.dumps(obj, ensure_ascii=False)
