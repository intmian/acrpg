export function publicLog(summary, liveRun) {
  const summaryLog = summary?.result?.chat_log?.filter((entry) => entry.message);
  if (summaryLog?.length) {
    return summaryLog.map((entry, index) => ({
      ...entry,
      seq: entry.seq ?? index + 1,
      playerName: playerNameFromSummary(entry.player, summary)
    }));
  }
  return (liveRun?.observer_log ?? [])
    .filter((entry) => entry.public_message)
    .map((entry) => ({
      player: entry.player,
      playerName: playerName(entry.player, liveRun),
      phase: entry.action,
      round: liveRoundFromEvents(liveRun?.events),
      message: entry.public_message,
      seq: entry.seq
    }));
}

export function observerLog(summary, liveRun) {
  return summary?.observer_log ?? liveRun?.observer_log ?? [];
}

export function visiblePlayers(configuredProfiles, liveRun) {
  const livePlayers = liveRun?.public_state?.players?.length
    ? liveRun.public_state.players
    : liveRun?.players;
  const source = livePlayers?.length ? livePlayers : configuredProfiles;
  return source.map((player, index) => ({
    id: player.id || `P${index + 1}`,
    name: player.name || `席位 ${index + 1}`,
    strategy: player.strategy ?? 3,
    chaos: player.chaos ?? 1,
    style: player.style || "自然",
    persona: player.persona || "",
    talkativeness: player.talkativeness ?? 3,
    fallibility: player.fallibility ?? 2
  }));
}

export function buildPlayerCards({ players, liveRun, summary, elapsed }) {
  const speeches = publicLog(summary, liveRun);
  const thoughts = observerLog(summary, liveRun);
  const waiting = new Set(liveRun?.pending?.waiting_for ?? []);
  const collected = new Set(liveRun?.pending?.collected ?? []);
  const complete = Boolean(summary || liveRun?.status === "complete");
  return players.map((player) => {
    const playerSpeeches = speeches.filter((entry) => entry.player === player.id);
    const playerThoughts = thoughts.filter((entry) => entry.player === player.id);
    const latestSpeech = playerSpeeches[playerSpeeches.length - 1];
    const latestThought = playerThoughts[playerThoughts.length - 1];
    let status = complete ? "收局" : "待命";
    if (waiting.has(player.id)) status = "思考中";
    else if (collected.has(player.id)) status = "已行动";
    return {
      ...player,
      shortName: shortDisplayName(player.name),
      status,
      thinkingSeconds: status === "思考中" ? elapsed : 0,
      role: playerRole(player.id, summary),
      side: playerSide(player.id, summary),
      activity: playerRoundActivity(player.id, summary, liveRun),
      latestSpeech,
      latestThought,
      speeches: playerSpeeches.slice(-6).reverse(),
      thoughts: playerThoughts.slice(-4).reverse()
    };
  });
}

export function publicDiscussionItems(summary, liveRun, roundFilter) {
  const thoughts = observerLog(summary, liveRun);
  const selectedRound = roundFilter && roundFilter !== "all" ? Number(roundFilter) : null;
  return publicLog(summary, liveRun)
    .filter((entry) => (selectedRound ? Number(entry.round || liveRoundFromEvents(liveRun?.events)) === selectedRound : true))
    .slice(-16)
    .reverse()
    .map((entry) => {
      const relatedThought =
        thoughts.find((thought) => thought.player === entry.player && thought.public_message === entry.message) ||
        thoughts.find((thought) => thought.player === entry.player && Number(thought.round) === Number(entry.round));
      return {
        key: `discussion-${entry.seq || entry.player}-${entry.round || "live"}`,
        label: shortDisplayName(entry.playerName || displayName(entry.player, liveRun, summary)),
        text: entry.message,
        color: "blue",
        round: entry.round,
        discussion: entry,
        thought: relatedThought
      };
    });
}

export function latestEvent(liveRun) {
  const events = liveRun?.events ?? [];
  return events.length ? events[events.length - 1] : null;
}

export function liveOverviewItems(liveRun) {
  return (liveRun?.events ?? []).slice(-20).reverse().map((event) => ({
    key: `${event.seq}-${event.type}`,
    color: eventColor(event.type),
    text: eventLabel(event, liveRun),
    event
  }));
}

export function roundItems(summary, liveRun, roundFilter) {
  const latestRound = liveRoundFromEvents(liveRun?.events);
  const selectedRound = roundFilter && roundFilter !== "all" ? Number(roundFilter) : null;
  const speeches = publicLog(summary, liveRun)
    .filter((entry) => (selectedRound ? Number(entry.round || latestRound) === selectedRound : true))
    .slice(-8)
    .reverse()
    .map((entry) => ({
      key: `speech-${entry.seq || entry.player}-${entry.message}`,
      label: entry.playerName || playerName(entry.player, liveRun),
      text: entry.message
    }));
  if (speeches.length) return speeches;
  return liveOverviewItems(liveRun)
    .filter((item) => (selectedRound ? Number(item.event?.data?.round) === selectedRound : true))
    .slice(0, 6)
    .map((item) => ({ ...item, label: "进度" }));
}

export function overviewItems(summary) {
  const result = summary?.result;
  if (!result) return [];
  if (summary.game === "texas_holdem") {
    return [
      { key: "community", color: "blue", text: `公共牌：${(result.community || []).join(" ")}` },
      { key: "winner", color: "green", text: `胜者：${playerNameFromSummary(result.winner, summary)}` },
      { key: "reason", color: "gray", text: `原因：${result.reason}` }
    ];
  }
  return [
    { key: "result", color: result.winner === "blue" ? "green" : "red", text: `结局：${result.reason}` },
    ...(result.quest_history || []).map((quest) => ({
      key: `quest-${quest.round}`,
      color: quest.success ? "green" : "red",
      text: `任务 ${quest.round}：${displayNames(quest.team, null, summary).join("、")}，${quest.success ? "成功" : "失败"}，失败牌 ${quest.fail_count}`
    })),
    ...(result.vote_history || []).map((vote) => ({
      key: `vote-${vote.round}-${vote.attempt}`,
      color: "blue",
      text: `投票 ${vote.round}.${vote.attempt}：赞成 ${vote.approve_count} / 反对 ${vote.reject_count}`
    }))
  ];
}

export function phaseLabel(value) {
  return {
    setup: "准备",
    team_building: "组队",
    discussion: "讨论",
    voting: "投票",
    quest: "任务",
    assassination: "刺杀",
    decision: "行动",
    game_over: "结束"
  }[value] ?? value ?? "未开始";
}

export function actionLabel(value) {
  return {
    nominate_team: "提名队伍",
    discuss: "讨论",
    vote_team: "投票",
    quest_card: "任务牌",
    assassinate: "刺杀",
    texas_action: "德州行动"
  }[value] ?? value ?? "待命";
}

export function eventLabel(event, liveRun, summary) {
  return eventText(event, liveRun, summary);
}

export function eventText(event, liveRun, summary) {
  const data = event?.data || {};
  if (event?.type === "game_started") return `对局开始，首位队长：${shortDisplayName(displayName(data.leader, liveRun, summary))}`;
  if (event?.type === "hand_started") return `德州牌局开始，玩家 ${data.players?.length ?? 0} 人`;
  if (event?.type === "team_nominated") return `提名队伍：${shortDisplayNames(data.team || [], liveRun, summary).join("、")}`;
  if (event?.type === "discussion_finished") return "讨论结束，进入投票";
  if (event?.type === "team_vote_resolved") return `投票结果：赞成 ${data.approve_count} / 反对 ${data.reject_count}`;
  if (event?.type === "quest_resolved") return `任务${data.success ? "成功" : "失败"}，失败牌 ${data.fail_count}`;
  if (event?.type === "decision_submitted") return `${shortDisplayName(displayName(data.player, liveRun, summary))} 完成${actionLabel(data.action)}`;
  if (event?.type === "showdown_resolved") return `德州摊牌，胜者 ${shortDisplayName(displayName(data.winner, liveRun, summary))}`;
  if (event?.type === "assassination_resolved") return `刺杀 ${shortDisplayName(displayName(data.target, liveRun, summary))}，${data.winner === "red" ? "红方获胜" : "蓝方守住"}`;
  return readableEventType(event?.type) ?? "等待事件";
}

export function scoreText(summary, liveRun) {
  const score = summary?.result?.score || liveRun?.public_state?.score;
  if (!score) return "未计分";
  return `蓝方 ${score.blue ?? 0} / 红方 ${score.red ?? 0}`;
}

export function liveRoundFromEvents(events = []) {
  for (let index = events.length - 1; index >= 0; index -= 1) {
    const round = events[index]?.data?.round;
    if (round) return round;
  }
  return 1;
}

function playerName(playerId, liveRun) {
  if (!liveRun) return playerId;
  const players = liveRun.public_state?.players || liveRun.players || [];
  return players.find((player) => player.id === playerId)?.name || playerId;
}

export function displayName(playerId, liveRun, summary) {
  if (!playerId) return "";
  if (liveRun) {
    const name = playerName(playerId, liveRun);
    if (name !== playerId) return name;
  }
  return playerNameFromSummary(playerId, summary);
}

export function displayNames(playerIds = [], liveRun, summary) {
  return playerIds.map((playerId) => displayName(playerId, liveRun, summary));
}

export function shortDisplayName(value) {
  if (!value) return "";
  return String(value)
    .replace(/（.*?）/g, "")
    .replace(/\(.*?\)/g, "")
    .split(/[-—]/)[0]
    .trim();
}

export function shortDisplayNames(playerIds = [], liveRun, summary) {
  return displayNames(playerIds, liveRun, summary).map(shortDisplayName);
}

function playerRoundActivity(playerId, summary, liveRun) {
  const speeches = publicLog(summary, liveRun)
    .filter((entry) => entry.player === playerId)
    .map((entry) => ({
      type: "speech",
      round: Number(entry.round || liveRoundFromEvents(liveRun?.events)),
      phase: entry.phase,
      text: entry.message,
      seq: entry.seq
    }));
  const thoughts = observerLog(summary, liveRun)
    .filter((entry) => entry.player === playerId)
    .map((entry) => ({
      type: "thought",
      round: Number(entry.round || liveRoundFromEvents(liveRun?.events)),
      action: entry.action,
      text: entry.internal_thoughts,
      publicMessage: entry.public_message,
      seq: entry.seq
    }));
  const decisions = [
    ...thoughts.map((entry) => ({
      type: "decision",
      round: entry.round,
      action: entry.action,
      text: `${actionLabel(entry.action)}${entry.publicMessage ? `：${entry.publicMessage}` : ""}`,
      seq: entry.seq
    })),
    ...(liveRun?.events || [])
      .filter((event) => event.type === "decision_submitted" && event.data?.player === playerId)
      .map((event) => ({
        type: "decision",
        round: Number(event.data?.round || liveRoundFromEvents(liveRun?.events)),
        action: event.data?.action,
        text: `${actionLabel(event.data?.action)} 已提交`,
        seq: event.seq
      }))
  ];
  return [...speeches, ...thoughts, ...decisions]
    .filter((entry) => entry.text)
    .sort((a, b) => Number(b.round || 0) - Number(a.round || 0) || Number(b.seq || 0) - Number(a.seq || 0));
}

function playerRole(playerId, summary) {
  return summary?.result?.roles?.[playerId] || "";
}

function playerSide(playerId, summary) {
  const roleKey = summary?.result?.role_keys?.[playerId] || "";
  if (["merlin", "percival", "loyal_servant"].includes(roleKey)) return "蓝方";
  if (roleKey) return "红方";
  return "";
}

function playerNameFromSummary(playerId, summary) {
  const players = summary?.players || [];
  return players.find((player) => player.id === playerId)?.name || playerId;
}

function readableEventType(value) {
  return {
    game_started: "对局开始",
    hand_started: "牌局开始",
    team_nominated: "队伍已提名",
    discussion_finished: "讨论结束",
    team_vote_resolved: "投票完成",
    quest_resolved: "任务完成",
    decision_submitted: "玩家已行动",
    showdown_resolved: "摊牌完成",
    assassination_resolved: "刺杀完成"
  }[value] ?? value;
}

function eventColor(value = "") {
  if (value.includes("resolved")) return "green";
  if (value.includes("nominated") || value.includes("started")) return "blue";
  return "gray";
}
