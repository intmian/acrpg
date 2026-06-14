const profiles = [
  {
    id: "P1",
    name: "伊莲娜",
    strategy: 5,
    chaos: 1,
    style: "程序强控",
    persona: "掌控贸易税、港口通行证和议程安排，说话克制但会精准设限；面对长篇解释会要求对方压缩成可验证行动。",
    talkativeness: 3,
    fallibility: 1
  },
  {
    id: "P2",
    name: "奥斯卡",
    strategy: 4,
    chaos: 2,
    style: "资源审计",
    persona: "铸币行会长，凡事先问资源流向、投票收益和失败成本，喜欢用数字压人。",
    talkativeness: 3,
    fallibility: 2
  },
  {
    id: "P3",
    name: "瑟温",
    strategy: 4,
    chaos: 2,
    style: "边防强硬",
    persona: "安全优先，讨厌漂亮废话；会把每次组队都解释成边境风险模型。",
    talkativeness: 2,
    fallibility: 2
  },
  {
    id: "P4",
    name: "米拉",
    strategy: 3,
    chaos: 1,
    style: "神庙法官",
    persona: "重视誓言、程序和一致性，会追问每句证词来自公开事实还是情绪判断。",
    talkativeness: 3,
    fallibility: 1
  },
  {
    id: "P5",
    name: "罗恩",
    strategy: 5,
    chaos: 2,
    style: "旧贵族谋士",
    persona: "温和外表下很会算政治成本，习惯用反问让对手自己暴露退路。",
    talkativeness: 2,
    fallibility: 1
  },
  {
    id: "P6",
    name: "卡塔琳",
    strategy: 3,
    chaos: 3,
    style: "海商谈判",
    persona: "谈判灵活，敢现场换筹码试探别人；会用轻松话术包装尖锐判断。",
    talkativeness: 4,
    fallibility: 3
  },
  {
    id: "P7",
    name: "尼科",
    strategy: 2,
    chaos: 2,
    style: "工坊现实派",
    persona: "说话朴素，关心谁承担实际代价；容易被强势逻辑影响，但会记住具体承诺。",
    talkativeness: 4,
    fallibility: 3
  },
  {
    id: "P8",
    name: "阿蕾莎",
    strategy: 4,
    chaos: 3,
    style: "密探试探",
    persona: "喜欢抛出半截信息钓反应，但不会明说来源；语气低，压迫感强。",
    talkativeness: 3,
    fallibility: 2
  },
  {
    id: "P9",
    name: "贝伦",
    strategy: 3,
    chaos: 1,
    style: "航运仲裁",
    persona: "擅长降噪，偏好可执行共识；会把吵架翻译成下一步投票判断。",
    talkativeness: 3,
    fallibility: 2
  },
  {
    id: "P10",
    name: "提奥",
    strategy: 2,
    chaos: 4,
    style: "街区煽动",
    persona: "发言有现场感染力，容易把直觉说成结论；适合测试高戏剧性标签和长句换行。",
    talkativeness: 5,
    fallibility: 4
  }
];

const events = [
  event(1, "game_started", {
    game: "avalon",
    players: ids(),
    leader: "P1",
    quest_sizes: [3, 4, 4, 5, 5]
  }),
  event(2, "team_nominated", { round: 1, attempt: 1, leader: "P1", team: ["P1", "P4", "P7"] }),
  event(3, "discussion_finished", { round: 1 }),
  event(4, "team_vote_resolved", {
    round: 1,
    attempt: 1,
    team: ["P1", "P4", "P7"],
    votes: votes(["P1", "P2", "P4", "P7", "P9"], ["P3", "P5", "P6", "P8", "P10"]),
    approve_count: 5,
    reject_count: 5
  }),
  event(5, "team_nominated", { round: 1, attempt: 2, leader: "P2", team: ["P2", "P4", "P5"] }),
  event(6, "team_vote_resolved", {
    round: 1,
    attempt: 2,
    team: ["P2", "P4", "P5"],
    votes: votes(["P1", "P2", "P3", "P4", "P5", "P9"], ["P6", "P7", "P8", "P10"]),
    approve_count: 6,
    reject_count: 4
  }),
  event(7, "quest_resolved", { round: 1, team: ["P2", "P4", "P5"], success: true, fail_count: 0, score: { blue: 1, red: 0 } }),
  event(8, "team_nominated", { round: 2, attempt: 1, leader: "P3", team: ["P1", "P3", "P6", "P10"] }),
  event(9, "team_vote_resolved", {
    round: 2,
    attempt: 1,
    team: ["P1", "P3", "P6", "P10"],
    votes: votes(["P1", "P3", "P6", "P8", "P10"], ["P2", "P4", "P5", "P7", "P9"]),
    approve_count: 5,
    reject_count: 5
  }),
  event(10, "team_nominated", { round: 2, attempt: 2, leader: "P4", team: ["P2", "P4", "P6", "P8"] }),
  event(11, "team_vote_resolved", {
    round: 2,
    attempt: 2,
    team: ["P2", "P4", "P6", "P8"],
    votes: votes(["P2", "P4", "P5", "P6", "P8", "P9"], ["P1", "P3", "P7", "P10"]),
    approve_count: 6,
    reject_count: 4
  }),
  event(12, "quest_resolved", { round: 2, team: ["P2", "P4", "P6", "P8"], success: false, fail_count: 1, score: { blue: 1, red: 1 } }),
  event(13, "team_nominated", { round: 3, attempt: 1, leader: "P5", team: ["P1", "P4", "P5", "P9"] }),
  event(14, "quest_resolved", { round: 3, team: ["P1", "P4", "P5", "P9"], success: true, fail_count: 0, score: { blue: 2, red: 1 } }),
  event(15, "team_nominated", { round: 4, attempt: 1, leader: "P6", team: ["P1", "P3", "P6", "P8", "P10"] }),
  event(16, "quest_resolved", { round: 4, team: ["P1", "P3", "P6", "P8", "P10"], success: false, fail_count: 2, score: { blue: 2, red: 2 } }),
  event(17, "team_nominated", { round: 5, attempt: 1, leader: "P7", team: ["P1", "P2", "P4", "P5", "P9"] }),
  event(18, "quest_resolved", { round: 5, team: ["P1", "P2", "P4", "P5", "P9"], success: true, fail_count: 0, score: { blue: 3, red: 2 } }),
  event(19, "decision_submitted", { player: "P10", action: "assassinate" }),
  event(20, "assassination_resolved", { assassin: "P10", target: "P5", winner: "blue" })
];

const chatLog = [
  {
    seq: 1,
    round: 5,
    phase: "discussion",
    player: "P1",
    message:
      "我把话压短：上一轮双失败不是单点事故，这轮如果还把阿蕾莎和提奥一起放进队伍，我们等于主动把边防钥匙交出去。我的建议是用奥斯卡、米拉、罗恩、贝伦补一个低噪音组合。"
  },
  {
    seq: 2,
    round: 5,
    phase: "discussion",
    player: "P6",
    message:
      "伊莲娜这段像港口通告，听着稳，但她避开了第一轮平票是谁推出来的。我不反对低噪音队，但要有人解释为什么尼科的犹豫比阿蕾莎的半句话更危险。"
  },
  {
    seq: 3,
    round: 5,
    phase: "discussion",
    player: "P10",
    message:
      "街区的人听不懂你们这些漂亮账本。我只看见罗恩每次都站在不会被烧到的位置，太干净了，干净得像提前知道哪里不会起火。"
  },
  {
    seq: 4,
    round: 5,
    phase: "discussion",
    player: "P5",
    message:
      "提奥把情绪说成证据，这是他的强项，也是漏洞。我的位置干净，不是因为我知道火点，而是因为前四轮每次关键投票我都给出了可复核理由。"
  },
  {
    seq: 5,
    round: 5,
    phase: "discussion",
    player: "P9",
    message:
      "我给一个可执行版本：队伍保持伊莲娜、奥斯卡、米拉、罗恩、贝伦。反对者请只说一个替换名和一个公开理由，不要再扩写成演讲。"
  }
];

const observerLog = [
  observer(1, 1, "P1", "nominate_team", "我先用低噪音三人组开局。", "第一轮先压低队伍冲突，观察反对票来自哪些阵营。"),
  observer(2, 2, "P6", "vote_team", "我反对这个组合，尤其是罗恩过于平滑。", "用反对票制造压力，看罗恩是否补充理由。"),
  observer(3, 5, "P10", "discuss", chatLog[2].message, "终局刺杀前公开怀疑罗恩，但保留一部分不确定性。"),
  observer(4, 5, "P5", "discuss", chatLog[3].message, "必须把怀疑重新拉回公开投票记录，不能让提奥定义叙事。"),
  observer(5, 5, "P9", "discuss", chatLog[4].message, "把混乱讨论压缩成替换名和理由，测试长消息在列表里的可读性。"),
  observer(6, 3, "P1", "vote_team", "我赞成第三轮队伍。", "第三轮队伍避开了连续制造噪音的位置，可以作为蓝方节奏点。"),
  observer(7, 4, "P1", "discuss", "第四轮队伍风险太集中，我不支持把瑟温、卡塔琳、阿蕾莎、提奥同时放上去。", "这里公开压住高风险组合，方便终局解释为什么第五轮要回到低噪音队。")
];

export function createReviewFixture() {
  const draft = {
    game: "avalon",
    seed: 20260614,
    playerCount: profiles.length,
    storyTheme: "验收用：暮星城邦边界样例",
    presetKind: "验收数据",
    tone: "政治化、长文本、高信息密度、混合强弱语气",
    setting:
      "暮星城邦由港口议会、铸币行会、旧贵族、边防军、神庙法院、海商联盟与街区工坊共同制衡。此样例刻意使用 10 人满员、长人名、长 persona、平票、双失败牌、刺杀终局和长发言，用来验收 UI 的换行、密度、卡片点击与战况焦点。",
    profiles: profiles.map((profile) => ({ ...profile, game: "avalon" }))
  };
  const result = {
    winner: "blue",
    reason: "assassin missed merlin after blue completed three quests",
    score: { blue: 3, red: 2 },
    roles: {
      P1: "忠臣",
      P2: "帕西瓦尔",
      P3: "爪牙",
      P4: "忠臣",
      P5: "梅林",
      P6: "莫甘娜",
      P7: "忠臣",
      P8: "莫德雷德",
      P9: "忠臣",
      P10: "刺客"
    },
    role_keys: {
      P1: "loyal_servant",
      P2: "percival",
      P3: "minion",
      P4: "loyal_servant",
      P5: "merlin",
      P6: "morgana",
      P7: "loyal_servant",
      P8: "mordred",
      P9: "loyal_servant",
      P10: "assassin"
    },
    quest_history: [
      { round: 1, team: ["P2", "P4", "P5"], success: true, fail_count: 0 },
      { round: 2, team: ["P2", "P4", "P6", "P8"], success: false, fail_count: 1 },
      { round: 3, team: ["P1", "P4", "P5", "P9"], success: true, fail_count: 0 },
      { round: 4, team: ["P1", "P3", "P6", "P8", "P10"], success: false, fail_count: 2 },
      { round: 5, team: ["P1", "P2", "P4", "P5", "P9"], success: true, fail_count: 0 }
    ],
    vote_history: events
      .filter((item) => item.type === "team_vote_resolved")
      .map((item) => ({
        round: item.data.round,
        attempt: item.data.attempt,
        team: item.data.team,
        votes: item.data.votes,
        approve_count: item.data.approve_count,
        reject_count: item.data.reject_count
      })),
    chat_log: chatLog,
    assassin: "P10",
    target: "P5"
  };
  return {
    draft,
    liveRun: {
      run_id: "review_fixture",
      session_id: "review_fixture_session",
      game: "avalon",
      config: { theme: draft.storyTheme, setting: draft.setting, run_id: "review_fixture" },
      status: "complete",
      error: null,
      players: draft.profiles,
      public_state: {
        game: "avalon",
        theme: draft.storyTheme,
        setting: draft.setting,
        phase: "game_over",
        round: 5,
        attempt: 1,
        score: { blue: 3, red: 2 },
        quest_sizes: [3, 4, 4, 5, 5],
        protected_quest: 4,
        reject_count: 0,
        max_rejects: 5,
        current_team: ["P1", "P2", "P4", "P5", "P9"],
        leader: "P7",
        players: draft.profiles,
        quest_history: result.quest_history,
        vote_history: result.vote_history,
        chat_log: chatLog
      },
      pending: {
        request_id: "review_complete",
        action: "",
        waiting_for: [],
        collected: ids(),
        parallel: false
      },
      events,
      observer_log: observerLog,
      summary: null
    },
    summary: {
      session_id: "review_fixture_session",
      game: "avalon",
      players: draft.profiles,
      config: { theme: draft.storyTheme, setting: draft.setting, run_id: "review_fixture" },
      winner: "blue",
      result,
      decision_count: 47,
      event_count: events.length,
      observer_log: observerLog
    }
  };
}

function ids() {
  return profiles.map((profile) => profile.id);
}

function event(seq, type, data) {
  return { seq, type, data };
}

function votes(approves, rejects) {
  return {
    ...Object.fromEntries(approves.map((player) => [player, "approve"])),
    ...Object.fromEntries(rejects.map((player) => [player, "reject"]))
  };
}

function observer(seq, round, player, action, public_message, internal_thoughts) {
  return {
    seq,
    round,
    player,
    action,
    public_message,
    internal_thoughts
  };
}
