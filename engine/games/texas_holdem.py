"""
德州扑克 (Texas Hold'em) — 无限注。

2-10 人。每人2张底牌 + 5张公共牌，四轮下注。
"""

import random
import copy
from engine.base_game import BaseGame

# ______________________________________________________________________________
# 牌组工具
# ______________________________________________________________________________

RANKS = "23456789TJQKA"
SUITS = "shdc"
SUIT_SYMBOLS = {"s": "♠", "h": "♥", "d": "♦", "c": "♣"}


def card_str(card: int) -> str:
    """整数 → 字符串，如 51='As'。"""
    return f"{RANKS[card // 4]}{SUITS[card % 4]}"


def card_display(card: int) -> str:
    """整数 → 显示字符串，如 51='A♠'。"""
    return f"{RANKS[card // 4]}{SUIT_SYMBOLS[SUITS[card % 4]]}"


# ______________________________________________________________________________
# 牌型判定
# ______________________________________________________________________________

def _rank_counts(cards: list[int]) -> dict[int, int]:
    """统计点数的出现次数。"""
    rc: dict[int, int] = {}
    for c in cards:
        r = c // 4
        rc[r] = rc.get(r, 0) + 1
    return rc


def _is_straight(ranks: list[int]) -> tuple[bool, int]:
    """
    判断5张牌是否顺子。
    返回 (is_straight, high_rank)。
    处理 A-2-3-4-5（high=3，即5）。
    """
    unique = sorted(set(ranks))
    if len(unique) < 5:
        return False, 0
    # 正常顺子
    for start in range(0, 9):
        needed = set(range(start, start + 5))
        if needed.issubset(unique):
            return True, start + 4
    # 低A顺子 (A-2-3-4-5)
    if {12, 0, 1, 2, 3}.issubset(unique):
        return True, 3  # 5 是最高牌
    return False, 0


def _evaluate_5(cards: list[int]) -> tuple[int, ...]:
    """
    评估5张牌。返回可比较的 tuple。
    格式: (category, kicker1, kicker2, ...)
    category: 9=同花顺, 8=四条, 7=葫芦, 6=同花, 5=顺子,
              4=三条, 3=两对, 2=一对, 1=高牌
    """
    ranks = [c // 4 for c in cards]
    suits_list = [c % 4 for c in cards]
    rc = _rank_counts(cards)
    flush = len(set(suits_list)) == 1
    straight, high = _is_straight(ranks)

    # 按(次数, 点数)降序排列
    sorted_ranks = sorted(ranks, key=lambda r: (rc[r], r), reverse=True)

    if flush and straight:
        return (9, high) if high != 14 else (10,)  # 皇家同花顺 或 普通同花顺
    if flush:
        # 高牌降序
        return (6,) + tuple(sorted(set(ranks), reverse=True)[:5])
    if straight:
        return (5, high)

    counts = sorted(rc.values(), reverse=True)
    if counts == [4, 1]:
        quad = [r for r, c in rc.items() if c == 4][0]
        kicker = [r for r, c in rc.items() if c == 1][0]
        return (8, quad, kicker)
    if counts == [3, 2]:
        trip = [r for r, c in rc.items() if c == 3][0]
        pair = [r for r, c in rc.items() if c == 2][0]
        return (7, trip, pair)
    if counts == [3, 1, 1]:
        trip = [r for r, c in rc.items() if c == 3][0]
        kickers = sorted([r for r, c in rc.items() if c == 1], reverse=True)
        return (4, trip) + tuple(kickers)
    if counts == [2, 2, 1]:
        pairs = sorted([r for r, c in rc.items() if c == 2], reverse=True)
        kicker = [r for r, c in rc.items() if c == 1][0]
        return (3, pairs[0], pairs[1], kicker)
    if counts == [2, 1, 1, 1]:
        pair = [r for r, c in rc.items() if c == 2][0]
        kickers = sorted([r for r, c in rc.items() if c == 1], reverse=True)
        return (2, pair) + tuple(kickers)
    # 高牌
    return (1,) + tuple(sorted(ranks, reverse=True))


def best_hand(hole: list[int], community: list[int]) -> tuple[tuple[int, ...], list[int]]:
    """
    从 2 底牌 + 最多 5 公共牌中选出最佳 5 张。
    返回 (best_score, best_5_cards)。
    """
    all_cards = hole + community
    best_score = (-1,)
    best_cards: list[int] = []

    from itertools import combinations
    for combo in combinations(all_cards, 5):
        score = _evaluate_5(list(combo))
        if score > best_score:
            best_score = score
            best_cards = list(combo)

    return best_score, best_cards


HAND_NAMES = {
    10: "皇家同花顺", 9: "同花顺", 8: "四条", 7: "葫芦",
    6: "同花", 5: "顺子", 4: "三条", 3: "两对", 2: "一对", 1: "高牌",
}


# ______________________________________________________________________________
# Game 类
# ______________________________________________________________________________


class Game(BaseGame):
    """德州扑克游戏引擎。"""

    def __init__(self):
        self.players: list[str] = []
        self.player_stacks: dict[str, int] = {}
        self.player_holes: dict[str, list[int]] = {}
        self.player_configs: dict[str, dict] = {}  # strategy, chaos, style

        self.total_hands = 20
        self.small_blind = 5
        self.big_blind = 10
        self.hand_number = 0
        self.dealer_idx = 0

        # 当前手牌状态
        self.community_cards: list[int] = []
        self.pot = 0
        self.deck: list[int] = []
        self.burned: list[int] = []
        self.current_round = ""     # preflop, flop, turn, river, showdown, settle
        self.current_bet = 0        # 当前轮最高下注
        self.min_raise = 0          # 最小加注额
        self.current_player_idx = 0
        self.last_raiser_idx: int | None = None

        # 玩家下注状态
        self.folded: dict[str, bool] = {}
        self.all_in: dict[str, bool] = {}
        self.current_round_bet: dict[str, int] = {}   # 本轮已下注
        self.total_bet_hand: dict[str, int] = {}       # 本手总计
        self.eliminated: dict[str, bool] = {}

        # 行动历史
        self.action_history: list[dict] = []

        # 并行收集（弃用，德州是顺序的）
        self._pending_action = ""
        self._pending_players: list[str] = []
        self._pending_decisions: dict[str, dict] = {}

    # __________________________________________________________________________
    # init
    # __________________________________________________________________________

    def init(self, players: list[str], config: dict) -> dict:
        n = len(players)
        if n < 2 or n > 10:
            return self._error("德州扑克支持 2-10 人。")

        self.players = list(players)
        self.total_hands = config.get("total_hands", 20)
        self.small_blind = config.get("small_blind", 5)
        self.big_blind = config.get("big_blind", 10)

        start_stack = config.get("starting_stack", 1000)
        for name in self.players:
            self.player_stacks[name] = start_stack
            self.player_configs[name] = {
                "strategy": config.get("strategies", {}).get(name, 3),
                "chaos": config.get("chaos_values", {}).get(name, 1),
                "style": config.get("styles", {}).get(name, "TAG"),
                "is_human": config.get("is_human", {}).get(name, False),
            }
            self.eliminated[name] = False

        # 随机起始庄位
        self.dealer_idx = random.randrange(n)
        self.hand_number = 0

        # 开始第一手
        return self._start_hand()

    # __________________________________________________________________________
    # _start_hand — 开始一手牌
    # __________________________________________________________________________

    def _start_hand(self) -> dict:
        self.hand_number += 1

        # 移动庄位（跳过已淘汰的）
        active = [i for i, name in enumerate(self.players) if not self.eliminated[name]]
        if len(active) < 2:
            winner = self.players[[i for i, name in enumerate(self.players)
                                   if not self.eliminated[name]][0]]
            return self._end_game()

        # 重置手牌状态（必须放在 _next_active 之前，后者依赖这些字段）
        self.community_cards = []
        self.pot = 0
        self.deck = list(range(52))
        random.shuffle(self.deck)
        self.burned = []
        self.current_round = "preflop"
        self.current_bet = self.big_blind
        self.min_raise = self.big_blind
        self.last_raiser_idx = None
        self.action_history = []

        for name in self.players:
            self.folded[name] = False
            self.all_in[name] = False
            self.current_round_bet[name] = 0
            self.total_bet_hand[name] = 0
            self.player_holes[name] = []

        # 庄位已在上一手结束时推进（见 _showdown / _settle_no_showdown），
        # 第一手使用 init 中随机分配的 dealer_idx，此处不重复推进。
        dealer_name = self.players[self.dealer_idx]

        # 发底牌
        for name in self.players:
            if not self.eliminated[name]:
                self.player_holes[name] = [self.deck.pop(), self.deck.pop()]

        # 盲注
        sb_idx = self._next_active(self.dealer_idx)
        bb_idx = self._next_active(sb_idx)

        sb_name = self.players[sb_idx]
        bb_name = self.players[bb_idx]

        sb_amount = min(self.small_blind, self.player_stacks[sb_name])
        self._deduct(sb_name, sb_amount)

        bb_amount = min(self.big_blind, self.player_stacks[bb_name])
        self._deduct(bb_name, bb_amount)
        self.current_bet = bb_amount
        self.min_raise = self.big_blind

        # 翻牌前首个行动者 = BB 的下一位
        self.current_player_idx = self._next_active(bb_idx)
        self.last_raiser_idx = bb_idx if bb_amount >= self.big_blind else None

        # 构建公告
        broadcast = self._broadcast(
            level="public",
            text=f"第{self.hand_number}/{self.total_hands}手牌 — 庄位: {dealer_name} [BTN]",
            panels={
                "hand_number": self.hand_number,
                "total_hands": self.total_hands,
                "dealer": dealer_name,
                "small_blind": self.small_blind,
                "big_blind": self.big_blind,
                "stacks": dict(self.player_stacks),
                "eliminated": [name for name, e in self.eliminated.items() if e],
            },
        )

        # 输出人类玩家底牌
        human_infos = []
        for name in self.players:
            if self._is_human(name):
                human_infos.append(
                    self._human_info(
                        player=name,
                        role="玩家",
                        side="neutral",
                        knowledge={},
                        hand=[card_display(c) for c in self.player_holes[name]],
                    )
                )

        # 翻牌前下注轮 — 第一个玩家
        next_action = self._betting_action()

        result: dict = {
            "type": "init_result" if self.hand_number == 1 else "hand_start",
            "broadcast": broadcast,
        }
        if human_infos:
            result["human_infos"] = human_infos
        result["next"] = next_action
        return result

    # __________________________________________________________________________
    # handle — 下注决策
    # __________________________________________________________________________

    def handle(self, player: str, decision: dict) -> dict:
        if player not in self.players:
            return self._error(f"未知玩家: {player}")

        expected = self.players[self.current_player_idx]
        if player != expected:
            return self._error(f"当前轮到 {expected}，不是你({player})。")

        action = decision.get("action", "fold")
        amount = decision.get("amount", 0)

        # 验证 & 执行
        err = self._validate_betting(player, action, amount)
        if err:
            return self._error(err)

        # 记录消息
        msg = decision.get("message", "")
        self.action_history.append({
            "hand": self.hand_number,
            "round": self.current_round,
            "player": player,
            "action": action,
            "amount": amount,
            "message": msg,
        })

        # 执行
        self._execute_betting(player, action, amount)

        # 检查下注轮是否结束
        if self._betting_round_over():
            return self._advance_round()
        else:
            # 移动到下一位
            self.current_player_idx = self._next_active(self.current_player_idx)
            return self._betting_action()

    # __________________________________________________________________________
    # 下注验证与执行
    # __________________________________________________________________________

    def _validate_betting(self, player: str, action: str, amount: int) -> str | None:
        if action == "fold":
            return None
        elif action == "check":
            if self.current_round_bet[player] < self.current_bet:
                return "还有未匹配的下注，不能 check。"
            return None
        elif action == "call":
            to_call = self.current_bet - self.current_round_bet[player]
            if to_call == 0:
                return "当前不需要跟注，你可以 check。"
            if amount != min(to_call, self.player_stacks[player]):
                return f"跟注金额应为 {min(to_call, self.player_stacks[player])}"
            return None
        elif action == "bet":
            if self.current_bet > 0:
                return "已有人下注，不能 bet（请用 raise）。"
            if amount < self.big_blind:
                return f"最小下注为大盲注 {self.big_blind}"
            if amount > self.player_stacks[player]:
                return f"筹码不足 ({self.player_stacks[player]})"
            return None
        elif action == "raise":
            if self.current_bet == 0:
                return "无人下注，请用 bet 而非 raise。"
            to_call = self.current_bet - self.current_round_bet[player]
            total = to_call + amount
            if total > self.player_stacks[player]:
                return f"筹码不足 ({self.player_stacks[player]})"
            if amount < self.min_raise:
                return f"最小加注额为 {self.min_raise}"
            # all-in 不足 min_raise 时允许
            if total >= self.player_stacks[player]:
                return None
            return None
        elif action == "all-in":
            return None
        else:
            return f"未知行动: {action}"

    def _execute_betting(self, player: str, action: str, amount: int):
        if action == "fold":
            self.folded[player] = True
            return

        if action == "check":
            return

        if action == "call":
            to_call = min(
                self.current_bet - self.current_round_bet[player],
                self.player_stacks[player],
            )
            self._deduct(player, to_call)
            return

        if action == "bet":
            self._deduct(player, amount)
            self.current_bet = self.current_round_bet[player]
            self.min_raise = amount
            self.last_raiser_idx = self.players.index(player)
            return

        if action == "raise":
            to_call = self.current_bet - self.current_round_bet[player]
            self._deduct(player, to_call + amount)
            self.current_bet = self.current_round_bet[player]
            self.min_raise = amount
            self.last_raiser_idx = self.players.index(player)
            return

        if action == "all-in":
            amt = self.player_stacks[player]
            self._deduct(player, amt)
            if self.current_round_bet[player] > self.current_bet:
                self.current_bet = self.current_round_bet[player]
                # 如果全下 >= current_bet + min_raise，算加注
                prev = self.total_bet_hand[player] - amt  # 简化处理
                self.last_raiser_idx = self.players.index(player)
            elif self.current_round_bet[player] < self.current_bet:
                pass  # 部分跟注，不算加注
            else:
                pass
            return

    def _deduct(self, player: str, amount: int):
        """从玩家扣除筹码，更新所有投注追踪。"""
        self.player_stacks[player] -= amount
        self.current_round_bet[player] += amount
        self.total_bet_hand[player] += amount
        self.pot += amount
        if self.player_stacks[player] == 0:
            self.all_in[player] = True

    # __________________________________________________________________________
    # 下注轮结束判定
    # __________________________________________________________________________

    def _betting_round_over(self) -> bool:
        active = self._active_players()
        if len(active) <= 1:
            return True

        # 全部all-in或fold → 直接结束
        if all(self.all_in[n] or self.folded[n]
               for n in self.players if not self.eliminated[n]):
            return True

        # 条件：所有存活且未all-in的玩家必须：(a)已行动过 且 (b)本轮下注等于 current_bet
        for idx in active:
            name = self.players[idx]
            if self.all_in[name]:
                continue
            if self.current_round_bet[name] < self.current_bet:
                return False
            if name not in self._acted_this_round():
                return False

        return True

    def _acted_this_round(self) -> set[str]:
        """本轮已行动过的存活玩家。"""
        acted = set()
        for entry in self.action_history:
            if entry["hand"] == self.hand_number and entry["round"] == self.current_round:
                acted.add(entry["player"])
        return acted

    def _advance_round(self) -> dict:
        """下注轮结束 → 发下一组公共牌或进入摊牌。"""
        self.current_bet = 0
        self.min_raise = 0
        self.last_raiser_idx = None
        for name in self.players:
            self.current_round_bet[name] = 0

        active = self._active_players()

        if self.current_round == "preflop":
            if len(active) <= 1:
                return self._settle_no_showdown()
            self.current_round = "flop"
            self.burned.append(self.deck.pop())
            self.community_cards.extend([self.deck.pop() for _ in range(3)])
            self.current_player_idx = self._next_active(self.dealer_idx)
            return self._betting_action()

        elif self.current_round == "flop":
            if len(active) <= 1:
                return self._settle_no_showdown()
            self.current_round = "turn"
            self.burned.append(self.deck.pop())
            self.community_cards.append(self.deck.pop())
            self.current_player_idx = self._next_active(self.dealer_idx)
            return self._betting_action()

        elif self.current_round == "turn":
            if len(active) <= 1:
                return self._settle_no_showdown()
            self.current_round = "river"
            self.burned.append(self.deck.pop())
            self.community_cards.append(self.deck.pop())
            self.current_player_idx = self._next_active(self.dealer_idx)
            return self._betting_action()

        elif self.current_round == "river":
            return self._showdown()

        return self._error(f"未知下注轮: {self.current_round}")

    # __________________________________________________________________________
    # 摊牌
    # __________________________________________________________________________

    def _showdown(self) -> dict:
        active = self._active_players()
        active_names = [self.players[i] for i in active]

        if len(active_names) == 0:
            return self._end_game()
        if len(active_names) == 1:
            return self._settle_no_showdown()

        # 计算边池
        side_pots = self._calculate_side_pots(active_names)

        # 评估每个玩家
        evaluations = {}
        for name in active_names:
            score, cards = best_hand(self.player_holes[name], self.community_cards)
            evaluations[name] = {
                "score": score,
                "best_cards": [card_display(c) for c in sorted(cards, key=lambda c: (score, c // 4, c % 4), reverse=True)],
                "hand_name": HAND_NAMES.get(score[0], "未知"),
            }

        # 分配底池
        pot_distribution: dict[str, int] = {}
        for name in active_names:
            pot_distribution[name] = 0

        for pot_info in side_pots:
            eligible = pot_info["eligible"]
            if not eligible:
                continue
            best = max(eligible, key=lambda n: evaluations[n]["score"])
            # 检查平局
            winners = [n for n in eligible
                       if evaluations[n]["score"] == evaluations[best]["score"]]
            share = pot_info["amount"] // len(winners)
            for w in winners:
                pot_distribution[w] += share

        # 发筹码
        for name, amt in pot_distribution.items():
            self.player_stacks[name] += amt

        # 构建公告
        hole_display = {}
        for name in active_names:
            hole_display[name] = {
                "cards": [card_display(c) for c in self.player_holes[name]],
                "hand": evaluations[name]["hand_name"],
                "best_5": evaluations[name]["best_cards"],
            }

        winner_name = max(pot_distribution, key=pot_distribution.get)

        broadcast = self._broadcast(
            level="public",
            text=f"摊牌！{winner_name} 赢得 {pot_distribution[winner_name]} 筹码。",
            panels={
                "community_cards": [card_display(c) for c in self.community_cards],
                "players": hole_display,
                "pot_distribution": pot_distribution,
                "side_pots": side_pots,
            },
        )

        # 标记淘汰
        for name in self.players:
            if self.player_stacks[name] == 0 and not self.eliminated[name]:
                self.eliminated[name] = True

        # 检查游戏结束
        active_players = [n for n in self.players if not self.eliminated[n]]
        if self.hand_number >= self.total_hands or len(active_players) < 2:
            end = self._end_game()
            return self._compose(broadcast, end)

        # 下一手
        self.dealer_idx = self._next_dealer(self.dealer_idx)
        next_hand = self._start_hand()
        return self._compose(broadcast, next_hand)

    def _settle_no_showdown(self) -> dict:
        """单一玩家存活 → 直接赢得底池。"""
        active = self._active_players()
        if len(active) == 0:
            return self._end_game()

        winner = self.players[active[0]]
        won_amount = self.pot
        self.player_stacks[winner] += won_amount
        self.pot = 0

        broadcast = self._broadcast(
            level="public",
            text=f"所有人弃牌！{winner} 赢得 {won_amount} 筹码。",
            panels={"winner": winner, "pot": won_amount},
        )

        for name in self.players:
            if self.player_stacks[name] == 0 and not self.eliminated[name]:
                self.eliminated[name] = True

        active_names = [n for n in self.players if not self.eliminated[n]]
        if self.hand_number >= self.total_hands or len(active_names) < 2:
            end = self._end_game()
            return self._compose(broadcast, end)

        self.dealer_idx = self._next_dealer(self.dealer_idx)
        next_hand = self._start_hand()
        return self._compose(broadcast, next_hand)

    def _end_game(self) -> dict:
        ranks = sorted(
            [(name, self.player_stacks[name]) for name in self.players],
            key=lambda x: x[1],
            reverse=True,
        )
        return self._game_over(
            winner=ranks[0][0],
            result={
                "final_ranks": [{"name": name, "stack": stack} for name, stack in ranks],
                "total_hands": self.hand_number,
            },
        )

    # __________________________________________________________________________
    # 边池计算
    # __________________________________________________________________________

    def _calculate_side_pots(self, active_names: list[str]) -> list[dict]:
        """计算边池。返回 [{amount, eligible}]。"""
        bets = [(n, self.total_bet_hand[n]) for n in active_names]
        bets.sort(key=lambda x: x[1])

        side_pots = []
        prev_level = 0
        remaining = list(active_names)

        for name, level in bets:
            contribution = level - prev_level
            if contribution > 0:
                amount = contribution * len(remaining)
                side_pots.insert(0, {"amount": amount, "eligible": list(remaining)})
                prev_level = level
            remaining.remove(name)

        return side_pots

    # __________________________________________________________________________
    # 辅助
    # __________________________________________________________________________

    def _active_players(self) -> list[int]:
        """返回未淘汰且未弃牌的玩家索引。"""
        return [
            i for i, name in enumerate(self.players)
            if not self.eliminated[name] and not self.folded[name]
        ]

    def _next_active(self, from_idx: int) -> int:
        """从 from_idx 顺时针找下一个存活玩家（未淘汰且未弃牌）。"""
        n = len(self.players)
        for step in range(1, n + 1):
            idx = (from_idx + step) % n
            if not self.eliminated[self.players[idx]] and not self.folded[self.players[idx]]:
                return idx
        # 理论上不会到这里
        for step in range(1, n + 1):
            idx = (from_idx + step) % n
            if not self.eliminated[self.players[idx]]:
                return idx
        return from_idx

    def _next_dealer(self, from_idx: int) -> int:
        """从 from_idx 顺时针找下一个庄位（只看淘汰，不看弃牌——庄位在手间轮换）。"""
        n = len(self.players)
        for step in range(1, n + 1):
            idx = (from_idx + step) % n
            if not self.eliminated[self.players[idx]]:
                return idx
        return from_idx

    def _is_human(self, name: str) -> bool:
        """检查是否为人类玩家（从 config 推断）。"""
        return self.player_configs.get(name, {}).get("is_human", False)

    def _pending_status(self) -> dict:
        """返回当前等待决策的玩家，不包含任何玩家私有信息。"""
        if not self.players or self.current_round in ("showdown", "settle"):
            return {
                "pending_action": "",
                "waiting_for": [],
                "collected": [],
                "parallel": False,
            }

        player = self.players[self.current_player_idx]
        waiting = [] if self.eliminated.get(player, False) else [player]
        return {
            "pending_action": "betting" if waiting else "",
            "waiting_for": waiting,
            "collected": [],
            "parallel": False,
        }

    def _observe(self, player: str) -> dict:
        """重建当前行动玩家的可见观察。"""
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

    def _betting_action(self) -> dict:
        """构造当前玩家的下注行动请求。"""
        name = self.players[self.current_player_idx]
        public = self._public_state()
        private = self._private_state(name)
        legal = self._betting_legal(name)

        round_cn = {"preflop": "翻牌前", "flop": "翻牌", "turn": "转牌", "river": "河牌"}

        return self._action(
            player=name,
            action="betting",
            public=public,
            private=private,
            legal=legal,
            message=f"轮到你了（{round_cn.get(self.current_round, self.current_round)}）。请行动。",
        )

    def _betting_legal(self, player: str) -> list[dict]:
        stack = self.player_stacks[player]
        to_call = self.current_bet - self.current_round_bet[player]

        # 已全下玩家只能被动过牌（翻牌后自动推进到摊牌）
        if stack == 0 and self.all_in.get(player, False):
            return [{"action": "check"}]

        legal = [{"action": "fold"}]
        if to_call == 0:
            legal.append({"action": "check"})
        else:
            legal.append({"action": "call", "amount": min(to_call, stack)})

        if self.current_bet == 0:
            if stack >= self.big_blind:
                legal.append({"action": "bet", "min": self.big_blind, "max": stack})
        else:
            if to_call < stack:
                legal.append({"action": "raise", "min": self.min_raise,
                              "max": stack - to_call})

        if stack > 0:
            legal.append({"action": "all-in", "amount": stack})
        return legal

    # __________________________________________________________________________
    # 信息视图
    # __________________________________________________________________________

    def _public_state(self) -> dict:
        return {
            "hand_number": self.hand_number,
            "total_hands": self.total_hands,
            "round": self.current_round,
            "community_cards": [card_display(c) for c in self.community_cards],
            "pot": self.pot,
            "current_bet": self.current_bet,
            "stacks": {name: self.player_stacks[name] for name in self.players},
            "current_bets": {name: self.current_round_bet[name] for name in self.players},
            "folded": [name for name, f in self.folded.items() if f],
            "all_in": [name for name, a in self.all_in.items() if a],
            "dealer": self.players[self.dealer_idx],
            "action_history": [
                {"player": e["player"], "action": e["action"],
                 "amount": e["amount"], "message": e["message"]}
                for e in self.action_history
                if e["hand"] == self.hand_number
            ],
            "eliminated": [name for name, e in self.eliminated.items() if e],
        }

    def _private_state(self, player: str) -> dict:
        return {
            "hole_cards": [card_display(c) for c in self.player_holes.get(player, [])],
            "stack": self.player_stacks[player],
            "to_call": self.current_bet - self.current_round_bet.get(player, 0),
            "style": self.player_configs.get(player, {}),
        }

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
        elif what == "game_result":
            if self.hand_number >= self.total_hands:
                ranks = sorted(
                    [(name, self.player_stacks[name]) for name in self.players],
                    key=lambda x: x[1], reverse=True,
                )
                return self._info(ranks)
            return self._error("游戏尚未结束")
        elif what == "leaderboard":
            ranks = sorted(
                [(name, self.player_stacks[name]) for name in self.players],
                key=lambda x: x[1], reverse=True,
            )
            return self._info(ranks)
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
            "players": list(self.players),
            "player_stacks": dict(self.player_stacks),
            "player_holes": {n: list(c) for n, c in self.player_holes.items()},
            "player_configs": copy.deepcopy(self.player_configs),
            "total_hands": self.total_hands,
            "small_blind": self.small_blind,
            "big_blind": self.big_blind,
            "hand_number": self.hand_number,
            "dealer_idx": self.dealer_idx,
            "community_cards": list(self.community_cards),
            "pot": self.pot,
            "deck": list(self.deck),
            "burned": list(self.burned),
            "current_round": self.current_round,
            "current_bet": self.current_bet,
            "min_raise": self.min_raise,
            "current_player_idx": self.current_player_idx,
            "last_raiser_idx": self.last_raiser_idx,
            "folded": dict(self.folded),
            "all_in": dict(self.all_in),
            "current_round_bet": dict(self.current_round_bet),
            "total_bet_hand": dict(self.total_bet_hand),
            "eliminated": dict(self.eliminated),
            "action_history": copy.deepcopy(self.action_history),
        }

    def load(self, data: dict) -> None:
        self.players = list(data["players"])
        self.player_stacks = dict(data["player_stacks"])
        self.player_holes = {n: list(c) for n, c in data["player_holes"].items()}
        self.player_configs = copy.deepcopy(data.get("player_configs", {}))
        self.total_hands = data["total_hands"]
        self.small_blind = data["small_blind"]
        self.big_blind = data["big_blind"]
        self.hand_number = data["hand_number"]
        self.dealer_idx = data["dealer_idx"]
        self.community_cards = list(data["community_cards"])
        self.pot = data["pot"]
        self.deck = list(data["deck"])
        self.burned = list(data["burned"])
        self.current_round = data["current_round"]
        self.current_bet = data["current_bet"]
        self.min_raise = data.get("min_raise", 0)
        self.current_player_idx = data["current_player_idx"]
        self.last_raiser_idx = data.get("last_raiser_idx")
        self.folded = dict(data["folded"])
        self.all_in = dict(data["all_in"])
        self.current_round_bet = dict(data["current_round_bet"])
        self.total_bet_hand = dict(data["total_bet_hand"])
        self.eliminated = dict(data["eliminated"])
        self.action_history = copy.deepcopy(data["action_history"])

    # __________________________________________________________________________
    # 辅助
    # __________________________________________________________________________

    def _compose(self, broadcast: dict, next_msg: dict) -> dict:
        return {"type": "transition", "broadcast": broadcast, "next": next_msg}


def json_dump(obj) -> str:
    import json
    return json.dumps(obj, ensure_ascii=False)
