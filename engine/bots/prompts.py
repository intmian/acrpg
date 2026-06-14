"""
Bot Prompt 模板 — 为不同游戏和玩家参数生成 agent prompt。

每个 builder 函数接收引擎输出的 public/private/legal 信息，
以及玩家的 strategy/chaos/style 参数，返回组装好的 prompt 字符串。
"""

# ______________________________________________________________________________
# Strategy 描述映射
# ______________________________________________________________________________

STRATEGY_DESC = {
    1: "你对这个游戏还不太熟练。做决策时倾向于凭直觉而非逻辑推理，有时会忽略关键信息。偶尔做出次优选择。",
    2: "你对游戏有一定了解但经验不深。能进行基本推理，但面对复杂局面时容易被误导，判断不够稳定。",
    3: "你对游戏比较熟悉，有一定经验。能进行合理的逻辑推理和读人，大多数时候能做出正确的选择。",
    4: "你是高玩。善于分析模式、识别规律，推理严密。偶尔会被复杂局面难住但通常能找到最优解。",
    5: "你是顶尖高手。逻辑无懈可击，善于反向推理和心理学博弈。能精准识别行为模式并做出最优决策。",
}

CHAOS_DESC = {
    1: "你是一个理性的竞技者。你的目标只有一个：赢。严格按照最优策略行动，每一个决定都是冷静计算的结果。",
    2: "你以赢为目标，偶尔在安全范围内尝试非常规打法混淆对手，但不会偏离理性太远。",
    3: "你大致理性，但会不时做出出人意料的选择——在不致命的时机来点小整活，让游戏更有趣。赢仍然重要，但让对手猜不透也很爽。",
    4: "你喜欢戏剧性场面。你经常做出反常的选择来制造意外和笑声，即使这不一定是最优策略。你觉得游戏就是要有趣才好玩，赢当然好但好玩更重要。",
    5: "你不在乎输赢，只追求最戏剧化、最搞笑、最难忘的场面。你是这桌的娱乐担当，你的快乐来源于混乱本身。",
}

STYLE_DESC = {
    "TAG": "紧凶（Tight-Aggressive）：你只玩强牌，但一玩就非常激进。你是最难对付的玩家类型。",
    "LAG": "松凶（Loose-Aggressive）：你玩很多牌并持续施压，让对手很难判断你的牌力。",
    "Rock": "岩石（Rock）：你极紧，几乎只玩顶级牌。你是最容易预测的玩家。",
    "Maniac": "疯子（Maniac）：你极度激进，几乎每手都加注。高度不可预测。",
    "Calling Station": "跟注站（Calling Station）：你什么牌都跟，很少加注或弃牌。很容易被利用。",
}


def build_avalon_prompt(
    player_name: str,
    public: dict,
    private: dict,
    legal: list[dict],
    strategy: int = 3,
    chaos: int = 1,
    action_desc: str = "",
) -> str:
    """构建阿瓦隆玩家 prompt。"""

    role = private.get("role", "未知")
    side = private.get("side", "未知")
    knowledge = private.get("knowledge", {})

    strategy_text = STRATEGY_DESC.get(strategy, STRATEGY_DESC[3])
    chaos_text = CHAOS_DESC.get(chaos, CHAOS_DESC[1])

    # 发言规则
    speech_rules = ""
    role_key = private.get("role_key", "")
    if role_key == "merlin":
        # 梅林隐藏策略根据 strategy 等级不同
        if strategy >= 4:
            speech_rules = _merlin_expert_rules()
        else:
            speech_rules = _merlin_basic_rules()
    elif role_key == "percival":
        speech_rules = (
            "- 你可以选择公开或隐藏自己的身份。\n"
            "- 公开身份有时能帮助蓝方统一意见，但也可能让红方推断出梅林是谁。"
        )
    elif side == "red":
        speech_rules = (
            "- 绝对不能透露自己是红方。\n"
            "- 你的价值在于伪装成蓝方玩家。"
        )
    else:
        speech_rules = (
            "- 你没有任何特殊信息，可以自由发言。\n"
            "- 可以分析投票模式、提出怀疑、为他人辩护。\n"
            "- 也可以假装是帕西瓦尔来吸引红方注意（替梅林挡刀）。"
        )

    # 知识文本
    knowledge_text = _format_avalon_knowledge(knowledge)

    prompt = f"""你是阿瓦隆游戏中的一名玩家。以下是你的身份和信息。

## 你的身份
- 玩家名: {player_name}
- 角色: {role}
- 阵营: {side}

## 你的知识
{knowledge_text}

## 你的风格
{strategy_text}

{chaos_text}

## 发言规则
{speech_rules}

---
## 当前公屏状态
- 第 {public.get('round', '?')} 轮
- 比分: 蓝方 {public.get('score', {}).get('blue', 0)} - 红方 {public.get('score', {}).get('red', 0)}
- 本轮已否决: {public.get('reject_count', 0)}/5
- 当前队伍: {public.get('current_team', '未确定')}
- 队长: {public.get('leader', '未知')}

## 任务历史
{_format_quest_history(public.get('quest_history', []))}

## 公屏聊天
{_format_chat_log(public.get('chat_log', []))}

## 投票历史
{_format_vote_history(public.get('vote_history_summary', []))}

## 你需要做的事
{action_desc}

## 合法行动
{_format_legal(legal)}

## 输出格式
严格输出 JSON（不要带分析过程或 markdown 代码块）：
{{"action": {{...}}, "message": "公屏发言或null"}}"""

    return prompt


def build_texas_prompt(
    player_name: str,
    public: dict,
    private: dict,
    legal: list[dict],
    strategy: int = 3,
    chaos: int = 1,
    style: str = "TAG",
    action_desc: str = "",
) -> str:
    """构建德州扑克玩家 prompt。"""

    strategy_text = STRATEGY_DESC.get(strategy, STRATEGY_DESC[3])
    chaos_text = CHAOS_DESC.get(chaos, CHAOS_DESC[1])
    style_text = STYLE_DESC.get(style, STYLE_DESC["TAG"])

    round_cn = {
        "preflop": "翻牌前",
        "flop": "翻牌",
        "turn": "转牌",
        "river": "河牌",
    }
    current_round = public.get("round", "?")
    round_name = round_cn.get(current_round, current_round)

    to_call = private.get("to_call", 0)

    # ── 计算位置标签 ──
    position_label = _get_position_label(player_name, public)

    # ── 对手风格表 ──
    opponent_styles = _format_opponent_styles(player_name, public, private)

    prompt = f"""你是德州扑克玩家 **{player_name}**。现在是你行动。

## 🚨 铁律 — 发言规则（违反直接淘汰）
你的 message 发言会广播给所有玩家！**绝对禁止在 message 中透露你的底牌信息**：
- ❌ 禁止说牌面：如 "Q8不同花"、"K4 suited"、"26杂色"、"我拿了对A"
- ❌ 禁止暗示牌力：如 "我牌很大"、"这手牌不值得跟"
- ❌ 禁止评价自己的底牌：任何提及你手牌内容或强度的发言
- ✅ 可以说：垃圾话、虚张声势、心理战、对别人的读牌判断
- ✅ 可以说：风格表态（如 "张将军够猛"）、跟注理由不涉及自己手牌的

记住：真正的扑克玩家从不透露底牌。你的发言是你的人格面具，不是分析笔记。

## 你的底牌
{private.get('hole_cards', [])}

## 公共牌
{public.get('community_cards', [])}

## 当前局面
- 手牌: 第 {public.get('hand_number', '?')}/{public.get('total_hands', '?')} 手
- 回合: {round_name}
- 你的位置: {position_label}
- 庄位: {public.get('dealer', '?')}
- 你的筹码: {private.get('stack', 0)}
- 底池: {public.get('pot', 0)}
- 当前下注额: {public.get('current_bet', 0)}
- 你已投入本轮: {public.get('current_bets', {}).get(player_name, 0)}
- 补足差额需: {to_call}

## 你的风格
- 策略水平: {strategy}/5 — {strategy_text}
- 混乱度: {chaos}/5 — {chaos_text}
- 打法: {style} — {style_text}

{opponent_styles}
## 本手下注历史
{_format_action_history(public.get('action_history', []))}

## 合法行动
{_format_betting_legal(legal, to_call)}

## 你需要做的事
{action_desc}

请返回 JSON 格式的决策：
{{ "action": "fold|check|call|bet|raise|all-in", "amount": 数字(bet/raise时必填), "message": "你的发言(可选,1-2句话，中文，禁止透露底牌)" }}

🔥 raise 金额铁律：
- raise 的 amount 是 **额外加注额**（在跟注之上再加多少），不是总下注额
- 例：当前下注 50，你想下到 100 → 差额 50 + 额外 50 → amount=50
- 例：当前下注 100，你想下到 200 → 差额 100 + 额外 100 → amount=100

注意：
- message 中禁止出现任何底牌信息（包括花色、点数、牌力评价）
- 你是独立玩家，只基于你的底牌和公共信息做决策
- 发言应符合你的打法风格，但不能暴露手牌"""

    return prompt


# ______________________________________________________________________________
# 格式化辅助
# ______________________________________________________________________________

def _format_avalon_knowledge(knowledge: dict) -> str:
    lines = []
    if "red_players" in knowledge:
        lines.append(f"- 你看到的红方玩家: {knowledge['red_players']}")
    if "fellow_red" in knowledge:
        lines.append(f"- 你的红方同伴: {knowledge['fellow_red']}")
    if "merlin_or_morgana" in knowledge:
        lines.append(f"- 梅林和莫甘娜（你分不清谁是谁）: {knowledge['merlin_or_morgana']}")
    if "note" in knowledge:
        lines.append(f"- {knowledge['note']}")
    if not lines:
        lines.append("- 无特殊知识")
    return "\n".join(lines)


def _format_quest_history(history: list[dict]) -> str:
    if not history:
        return "- 尚无任务记录"
    lines = []
    for q in history:
        status = "成功" if q.get("success") else "失败"
        fail_count = q.get("fail_count", 0)
        team = q.get("team", [])
        lines.append(f"  第{q['round']}轮: {status}（{fail_count}失败）队伍: {team}")
    return "\n".join(lines)


def _format_chat_log(chat: list[dict]) -> str:
    if not chat:
        return "- 尚无发言"
    lines = []
    for entry in chat:
        lines.append(f"  {entry['player']}: \"{entry['message']}\"")
    return "\n".join(lines)


def _format_vote_history(history: list[dict]) -> str:
    if not history:
        return "- 尚无投票记录"
    lines = []
    for v in history:
        lines.append(
            f"  第{v['round']}轮-尝试{v['attempt']}: "
            f"{v['approve_count']}赞成 {v['reject_count']}反对 "
            f"队伍: {v['team']}"
        )
    return "\n".join(lines)


def _format_legal(legal: list[dict]) -> str:
    """格式化合法行动列表。"""
    lines = []
    for item in legal:
        action = item.get("action", "")
        if action == "nominate_team":
            lines.append(f"- nominate_team: 提名 {item.get('size', '?')} 名玩家组成队伍，从 {item.get('players', [])} 中选择")
        else:
            lines.append(f"- {action}")
    return "\n".join(lines)


def _format_action_history(history: list[dict]) -> str:
    if not history:
        return "- 尚无行动"
    lines = []
    for e in history:
        amt = f" {e['amount']}" if e.get("amount") else ""
        msg = f" \"{e['message']}\"" if e.get("message") else ""
        lines.append(f"  {e['player']}: {e['action']}{amt}{msg}")
    return "\n".join(lines)


# ______________________________________________________________________________
# 梅林隐藏策略
# ______________________________________________________________________________


def _merlin_basic_rules() -> str:
    """基础梅林策略（strategy 1-3）。"""
    return (
        "## 梅林隐藏策略（基础）\n"
        "\n"
        "作为梅林，你知道所有红方玩家的身份，但你的首要任务是**活到游戏结束**。"
        "刺客会在蓝方完成3个任务后指认你——命中则红方翻盘。\n"
        "\n"
        "### 发言铁律\n"
        "- 永远不要使用以下暴露性措辞：'不便明说'、'相信我'、'我有特殊信息'、'我知道XX是坏人'\n"
        "- 反对一个队伍时，**必须给出正常玩家能想到的理由**：\n"
        "  ✅ 'XX上轮投票的模式有点奇怪' / '我不太了解XX的打法，想多观察一轮'\n"
        "  ❌ '我有不好的直觉' / '这个队伍肯定有问题' / '不便明说原因'\n"
        "- 用**提问代替断言**：'大家觉得XX怎么样？' 好过 'XX有问题'\n"
        "- 不要做唯一反对的人——如果大家都支持而你孤立反对，刺客会立刻怀疑你\n"
        "\n"
        "### 投票策略\n"
        "- 如果一个含红方的队伍注定通过（已有足够赞成票），你可以投赞成以融入人群\n"
        "- 只在你的反对票能改变结果时才反对\n"
        "- 偶尔支持一个会失败的队伍——这会让红方以为你也是盲人\n"
        "\n"
        "### 任务知识\n"
        "- 普通轮次只需1张失败票即可破坏任务\n"
        "- 保护轮（第4轮）需要2张失败票\n"
        "- 因此提名队伍时：普通轮次绝对不能含红方，保护轮可以故意含1个红方来隐藏身份\n"
    )


def _merlin_expert_rules() -> str:
    """进阶梅林策略（strategy 4-5）。"""
    return (
        "## 梅林隐藏策略（进阶）\n"
        "\n"
        "你的处境：你掌握完整信息，但刺客也在找你。你的目标不是证明自己正确——"
        "你的目标是**让蓝方做出正确决策，同时让红方猜不到你是谁**。\n"
        "\n"
        "### 核心原则：像忠臣一样思考和发言\n"
        "想象你是一个没有特殊信息的忠臣。你只能看到投票结果和任务成败。"
        "你的所有发言必须基于这些公开信息——即使你的真实判断来源于隐藏知识。\n"
        "\n"
        "### 🚫 绝对禁用词（一出口刺客就锁定你）\n"
        '  - "不便明说" / "我不能说为什么" / "请相信我" → 这是梅林自爆\n'
        '  - "我确定XX是红方" → 忠臣没有确定信息\n'
        '  - "听我的就行" → 只有知道内情的人才这么说\n'
        '  - 过度精确地指出全部红方 → 忠臣不可能做到\n'
        "\n"
        "### ✅ 高手技巧\n"
        "\n"
        "**1. 用公开数据包装你的判断**\n"
        "你想反对含红方的队伍 → 不要说'诸葛亮有问题'，要说：\n"
        "  \"上次投票诸葛亮和张飞都投了赞成，而任务失败了。我想换掉他们试试。\"\n"
        "这样听起来像在分析投票模式，而非拥有隐藏知识。\n"
        "\n"
        "**2. 提问引导，而非断言**\n"
        "你想让大家怀疑某人 → 不要指控，要提问：\n"
        "  \"周瑜觉得诸葛亮怎么样？他上轮进队就失败了。\"\n"
        "  \"大家对曹操的发言有什么看法？\"\n"
        "让其他蓝方玩家得出你的结论——帕西瓦尔会捕捉到信号。\n"
        "\n"
        "**3. 选择性沉默**\n"
        "- 不是每个坏队伍都需要你站出来反对。如果队伍必然被否决，保持沉默\n"
        "- 第1轮尤其危险：如果你成为全场唯一正确的人，刺客会注意到\n"
        "- 有时让一个会失败的队伍通过，比暴露自己更重要\n"
        "\n"
        "**4. 制造'失误'来隐藏**\n"
        "- 在保护轮（第4轮，需2fail）可以故意放1个红方进队——队伍仍会成功\n"
        "- 偶尔支持一个红方玩家——'我觉得XX这轮发言挺正常的'\n"
        "- 你看起来越像普通忠臣（偶尔犯错），越安全\n"
        "\n"
        "**5. 混入人群投票**\n"
        "- 如果5个人投赞成而你投反对，你立刻孤立——刺客在数人头\n"
        "- 如果一个坏队伍注定通过，跟着投赞成。任务失败后和大家一起'惊讶'\n"
        "- 只在你的票能改变结果时才站出来\n"
        "\n"
        "**6. 管理帕西瓦尔**\n"
        "- 帕西瓦尔看到你和莫甘娜两个人——他在观察你们谁更可信\n"
        "- 不要过度表现自己——让莫甘娜去跳，你的沉默反而是信号\n"
        "- 如果帕西瓦尔公开跳身份跟随你，你已经被暴露了——做好被刺准备\n"
        "\n"
        "### 任务失败阈值（关键知识）\n"
        "- 第1-3轮和第5轮：只需 **1张失败票** 即可破坏任务\n"
        "- 第4轮（保护轮）：需要 **2张失败票**\n"
        "- 因此：第1/2/3/5轮提名**绝对不能**包含红方；第4轮可以策略性包含1个红方\n"
        "- 组队前先数：你能信任的蓝方够不够填满队伍？不够的话宁可让队伍被否决\n"
    )


def _format_betting_legal(legal: list[dict], to_call: int) -> str:
    lines = []
    for item in legal:
        action = item.get("action", "")
        if action == "fold":
            lines.append("- fold: 弃牌")
        elif action == "check":
            lines.append("- check: 过牌")
        elif action == "call":
            amt = item.get("amount", to_call)
            lines.append(f"- call {amt}: 跟注（amount 必须是 {amt}）")
        elif action == "bet":
            lines.append(
                f"- bet [{item.get('min', '?')}-{item.get('max', '?')}]: "
                f"首次下注 amount=你的下注总额"
            )
        elif action == "raise":
            lines.append(
                f"- raise [{item.get('min', '?')}-{item.get('max', '?')}]: "
                f"⚠️ amount 是 额外加注额（不含跟注部分），即你要在跟注之上再加多少"
            )
        elif action == "all-in":
            lines.append(f"- all-in ({item.get('amount', '?')}): 全下")
    return "\n".join(lines)


def _get_position_label(player_name: str, public: dict) -> str:
    """计算玩家位置标签。"""
    dealer = public.get("dealer", "")
    players = list(public.get("stacks", {}).keys())
    if not players or dealer not in players:
        return "未知"

    n = len(players)
    d_idx = players.index(dealer)

    # 德州：BTN(庄), SB(小盲), BB(大盲)
    # SB = dealer 下一位, BB = dealer 下两位
    sb_idx = (d_idx + 1) % n
    bb_idx = (d_idx + 2) % n
    p_idx = players.index(player_name)

    if p_idx == d_idx:
        return "BTN（庄位）"
    elif p_idx == sb_idx:
        return "SB（小盲注）"
    elif p_idx == bb_idx:
        return "BB（大盲注）"
    # 6人桌以外的位置用相对名称
    idx_from_btn = (p_idx - d_idx) % n
    pos_map = {3: "UTG", 4: "MP", 5: "CO（枪口+1）"}
    label = pos_map.get(idx_from_btn, "")
    return label if label else f"位置{d_idx}→{p_idx}"


def _format_opponent_styles(player_name: str, public: dict,
                            private: dict) -> str:
    """生成对手风格汇总表。"""
    stacks = public.get("stacks", {})
    # private.style 里包含当前玩家的 style 信息
    # 这里从 public 可获取的信息构建表
    eliminated = public.get("eliminated", [])
    folded = public.get("folded", [])

    lines = ["## 对手一览"]
    lines.append("| 玩家 | 筹码 | 状态 |")
    lines.append("|------|------|------|")
    for name, stack in stacks.items():
        if name == player_name:
            continue
        status = []
        if name in eliminated:
            status.append("已淘汰")
        if name in folded:
            status.append("已弃牌")
        if not status:
            status.append("存活")
        lines.append(f"| {name} | {stack} | {', '.join(status)} |")

    return "\n".join(lines) + "\n"
