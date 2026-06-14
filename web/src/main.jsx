import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import "antd/dist/reset.css";
import zhCN from "antd/locale/zh_CN";
import {
  Alert,
  Button,
  Col,
  ConfigProvider,
  Empty,
  Flex,
  Form,
  Input,
  InputNumber,
  List,
  Popover,
  Progress,
  Row,
  Segmented,
  Select,
  Slider,
  Space,
  Statistic,
  Tabs,
  Tag,
  Typography,
  theme
} from "antd";
import {
  CrownOutlined,
  EyeOutlined,
  FireOutlined,
  PlayCircleOutlined,
  RadarChartOutlined,
  ReloadOutlined,
  RobotOutlined,
  SettingOutlined,
  TeamOutlined,
  ThunderboltOutlined,
  UserSwitchOutlined
} from "@ant-design/icons";
import {
  generateRoom,
  generatedRoomFromPayload,
  modules,
  presetSummaries,
  randomizeProfiles,
  regenerateForTheme,
  resizeProfiles,
  serializeProfiles,
  themeOptions
} from "./themePresets";
import {
  actionLabel,
  buildPlayerCards,
  displayName,
  displayNames,
  eventLabel,
  latestEvent,
  liveOverviewItems,
  overviewItems,
  phaseLabel,
  publicDiscussionItems,
  scoreText,
  shortDisplayName,
  shortDisplayNames,
  visiblePlayers
} from "./liveModel";
import { createReviewFixture } from "./demoReviewData";
import "./styles.css";

const { Title, Text, Paragraph } = Typography;

const levelOptions = [1, 2, 3, 4, 5].map((value) => ({ label: `等级 ${value}`, value }));
const pokerStyleOptions = ["TAG", "LAG", "Rock", "Maniac", "Calling Station"].map((value) => ({ label: value, value }));
const thinkingOptions = [
  { label: "低", value: "low" },
  { label: "中", value: "medium" },
  { label: "高", value: "high" },
  { label: "极高", value: "xhigh" }
];

function App() {
  const [draft, setDraft] = useState(() => generateRoom("avalon"));
  const [mode, setMode] = useState("prepare");
  const [model, setModel] = useState("gpt-5.5");
  const [thinking, setThinking] = useState("medium");
  const [summary, setSummary] = useState(null);
  const [liveRun, setLiveRun] = useState(null);
  const [runState, setRunState] = useState({ status: "idle", startedAt: null, elapsed: 0 });
  const [selectedPlayerId, setSelectedPlayerId] = useState("P1");
  const [detailTab, setDetailTab] = useState("speech");
  const [error, setError] = useState("");
  const [rosterLoading, setRosterLoading] = useState(false);

  const activeModule = modules[draft.game];
  const loading = runState.status === "starting" || runState.status === "running";
  const players = useMemo(() => visiblePlayers(draft.profiles, liveRun), [draft.profiles, liveRun]);
  const playerCards = useMemo(
    () => buildPlayerCards({ players, liveRun, summary, elapsed: runState.elapsed }),
    [players, liveRun, summary, runState.elapsed]
  );

  useEffect(() => {
    if (!playerCards.some((player) => player.id === selectedPlayerId)) {
      setSelectedPlayerId(playerCards[0]?.id || "P1");
    }
  }, [playerCards, selectedPlayerId]);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("review") !== "1") return;
    const fixture = createReviewFixture();
    setDraft(fixture.draft);
    setLiveRun(fixture.liveRun);
    setSummary(fixture.summary);
    setRunState({ status: "complete", startedAt: Date.now(), elapsed: 0 });
    setSelectedPlayerId(fixture.draft.profiles[0]?.id || "P1");
    setError("");
    setMode("live");
  }, []);

  useEffect(() => {
    if (!loading || !runState.startedAt) return undefined;
    const timer = window.setInterval(() => {
      setRunState((current) => ({
        ...current,
        elapsed: Math.max(0, Math.floor((Date.now() - current.startedAt) / 1000))
      }));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [loading, runState.startedAt]);

  useEffect(() => {
    if (!loading || !liveRun?.run_id) return undefined;
    let stopped = false;
    async function pollRun() {
      try {
        const response = await fetch(`/api/runs/${liveRun.run_id}`);
        if (!response.ok) return;
        const payload = await response.json();
        if (stopped) return;
        setLiveRun(payload);
        if (payload.status === "error") {
          setError(payload.error || "后台对局异常结束");
          setRunState((current) => ({ ...current, status: "error" }));
        } else if (payload.summary) {
          setSummary(payload.summary);
          setRunState((current) => ({ ...current, status: "complete" }));
        } else if (payload.status === "running") {
          setRunState((current) => ({ ...current, status: "running" }));
        }
      } catch {
        // The next poll will recover if the local server is still running.
      }
    }
    pollRun();
    const timer = window.setInterval(pollRun, 1000);
    return () => {
      stopped = true;
      window.clearInterval(timer);
    };
  }, [loading, liveRun?.run_id]);

  function switchGame(nextGame) {
    const next = generateRoom(nextGame);
    setDraft(next);
    setSummary(null);
    setLiveRun(null);
    setRunState({ status: "idle", startedAt: null, elapsed: 0 });
    setSelectedPlayerId("P1");
    setError("");
    setMode("prepare");
  }

  function updatePlayerCount(nextCount) {
    setDraft((current) => ({
      ...current,
      playerCount: nextCount,
      profiles: resizeProfiles(current.profiles, current.game, nextCount, current.storyTheme)
    }));
  }

  function updateProfile(index, patch) {
    setDraft((current) => ({
      ...current,
      profiles: resizeProfiles(
        current.profiles.map((profile, itemIndex) => (itemIndex === index ? { ...profile, ...patch } : profile)),
        current.game,
        current.playerCount,
        current.storyTheme
      )
    }));
  }

  function applyTheme(themeName) {
    setDraft((current) => ({
      ...current,
      ...regenerateForTheme(themeName, current.game, current.playerCount)
    }));
  }

  function shuffleRoom() {
    const next = generateRoom(draft.game, draft.playerCount);
    setDraft(next);
    setSelectedPlayerId("P1");
    setError("");
  }

  function randomizeAiSettings() {
    setDraft((current) => ({
      ...current,
      seed: Math.floor(Math.random() * 900000) + 10000,
      profiles: randomizeProfiles(current.profiles, current.game)
    }));
  }

  async function runGame() {
    const runId = createRunId();
    const profileParams = serializeProfiles(draft.profiles, draft.game);
    setMode("live");
    setError("");
    setSummary(null);
    setLiveRun({
      run_id: runId,
      status: "starting",
      players: draft.profiles,
      public_state: { game: draft.game, theme: draft.storyTheme, setting: draft.setting, players: draft.profiles },
      events: [],
      observer_log: []
    });
    setRunState({ status: "starting", startedAt: Date.now(), elapsed: 0 });
    try {
      const params = new URLSearchParams({
        game: draft.game,
        seed: String(draft.seed ?? ""),
        players: String(draft.playerCount),
        backend: "codex-cli",
        model,
        thinking,
        theme: draft.storyTheme,
        setting: draft.setting || "",
        run_id: runId,
        ...profileParams
      });
      const response = await fetch(`/api/run/start?${params.toString()}`);
      const payload = await readResponsePayload(response);
      if (!response.ok) {
        throw new Error(payload?.error || payload?.message || `HTTP ${response.status}`);
      }
      setLiveRun((current) => ({ ...(current || {}), run_id: payload.run_id, status: payload.status }));
      setRunState((current) => ({ ...current, status: "running" }));
    } catch (runError) {
      setError(String(runError?.message || runError));
      setRunState((current) => ({ ...current, status: "error" }));
    }
  }

  async function generateRosterWithCodex() {
    setRosterLoading(true);
    setError("");
    try {
      const params = new URLSearchParams({
        game: draft.game,
        players: String(draft.playerCount),
        model,
        thinking
      });
      const response = await fetch(`/api/roster/generate?${params.toString()}`);
      const payload = await readResponsePayload(response);
      if (!response.ok) {
        throw new Error(payload?.error || payload?.message || `HTTP ${response.status}`);
      }
      setDraft((current) => ({
        ...current,
        ...generatedRoomFromPayload(payload, current.game, current.playerCount)
      }));
      setSelectedPlayerId("P1");
    } catch (generationError) {
      setError(String(generationError?.message || generationError));
    } finally {
      setRosterLoading(false);
    }
  }

  return (
    <ConfigProvider
      locale={zhCN}
      theme={{
        algorithm: theme.darkAlgorithm,
        token: {
          colorPrimary: "#2fd6a3",
          colorSuccess: "#72e06a",
          colorWarning: "#f0bc45",
          colorError: "#ff637d",
          borderRadius: 8,
          fontFamily:
            "ui-sans-serif, -apple-system, BlinkMacSystemFont, \"Segoe UI\", \"PingFang SC\", \"Microsoft YaHei\", sans-serif"
        },
        components: {
          Button: { controlHeight: 40 },
          Input: { colorBgContainer: "#20201b" },
          InputNumber: { colorBgContainer: "#20201b" },
          Select: { colorBgContainer: "#20201b" },
          Tabs: { itemSelectedColor: "#2fd6a3" }
        }
      }}
    >
      <div className="app-shell" data-testid="command-center">
        <header className="app-header">
          <div className="brand-block">
            <Text className="app-kicker">本地 AI 桌游竞技场</Text>
            <Title level={1}>acrpg</Title>
            <Paragraph>{mode === "prepare" ? "准备人物阵容、AI 玩家和运行参数。" : `${draft.storyTheme} / ${activeModule.label}`}</Paragraph>
          </div>
          <Tabs
            className="room-tabs"
            activeKey={mode}
            onChange={setMode}
            items={[
              { key: "prepare", label: <Space><SettingOutlined />准备室</Space> },
              { key: "live", label: <Space><RadarChartOutlined />对局现场</Space> }
            ]}
          />
        </header>

        {mode === "prepare" ? (
          <PrepareRoom
            draft={draft}
            activeModule={activeModule}
            model={model}
            thinking={thinking}
            loading={loading}
            error={error}
            onSwitchGame={switchGame}
            onPlayerCount={updatePlayerCount}
            onPatchDraft={setDraft}
            onTheme={applyTheme}
            onShuffle={shuffleRoom}
            onRandomizeAi={randomizeAiSettings}
            onModel={setModel}
            onThinking={setThinking}
            onProfile={updateProfile}
            onRun={runGame}
          />
        ) : (
          <LiveRoom
            draft={draft}
            activeModule={activeModule}
            runState={runState}
            error={error}
            liveRun={liveRun}
            summary={summary}
            loading={loading}
            playerCards={playerCards}
            selectedPlayerId={selectedPlayerId}
            detailTab={detailTab}
            thinking={thinking}
            onSelectPlayer={setSelectedPlayerId}
            onDetailTab={setDetailTab}
            onBackToPrepare={() => setMode("prepare")}
            onRun={runGame}
          />
        )}
      </div>
    </ConfigProvider>
  );
}

function PrepareRoom({
  draft,
  activeModule,
  model,
  thinking,
  loading,
  error,
  onSwitchGame,
  onPlayerCount,
  onPatchDraft,
  onTheme,
  onShuffle,
  onRandomizeAi,
  onModel,
  onThinking,
  onProfile,
  onRun
}) {
  const playerOptions = activeModule.playerOptions.map((value) => ({ label: `${value} 人`, value }));
  const presets = presetSummaries();
  return (
    <main className="prepare-grid">
      <section className="panel setup-panel">
        <PanelHead title="开局设置" status={activeModule.label} icon={<SettingOutlined />} />
        <div className="module-card">
          <Text type="secondary">游戏模块</Text>
          <Segmented
            className="module-switch"
            data-testid="module-switcher"
            value={draft.game}
            onChange={onSwitchGame}
            options={Object.entries(modules).map(([value, mod]) => ({ label: mod.label, value }))}
          />
          <Paragraph>{activeModule.subtitle}</Paragraph>
        </div>

        <Form layout="vertical" className="setup-form">
          <Form.Item label="人物预设">
            <Flex gap={8}>
              <Select value={draft.storyTheme} onChange={onTheme} options={themeOptions()} className="full-width" />
              <Button icon={<ReloadOutlined />} onClick={onShuffle} aria-label="换一个预设" />
            </Flex>
          </Form.Item>
          <PresetChooser presets={presets} selected={draft.storyTheme} onSelect={onTheme} />
          <Form.Item label="阵容名称">
            <Input
              value={draft.storyTheme}
              onChange={(event) => onPatchDraft((current) => ({ ...current, storyTheme: event.target.value }))}
            />
          </Form.Item>
          <Form.Item label="设定说明">
            <Input.TextArea
              value={draft.setting}
              autoSize={{ minRows: 4, maxRows: 7 }}
              onChange={(event) => onPatchDraft((current) => ({ ...current, setting: event.target.value }))}
            />
          </Form.Item>
          <div className="tone-panel">
            <Text type="secondary">整体语气</Text>
            <Text>{draft.tone}</Text>
          </div>
          <Row gutter={12}>
            <Col span={12}>
              <Form.Item label="随机种子">
                <InputNumber
                  value={draft.seed}
                  onChange={(value) => onPatchDraft((current) => ({ ...current, seed: value ?? 0 }))}
                  min={0}
                  className="full-width"
                />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item label="玩家人数">
                <Select value={draft.playerCount} onChange={onPlayerCount} options={playerOptions} />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={12}>
            <Col span={14}>
              <Form.Item label="AI 模型">
                <Input value={model} onChange={(event) => onModel(event.target.value)} />
              </Form.Item>
            </Col>
            <Col span={10}>
              <Form.Item label="思考强度">
                <Select value={thinking} onChange={onThinking} options={thinkingOptions} />
              </Form.Item>
            </Col>
          </Row>
          <Flex gap={10} wrap="wrap">
            <Button icon={<UserSwitchOutlined />} onClick={onRandomizeAi}>
              随机 AI 参数
            </Button>
            <Button type="primary" icon={<PlayCircleOutlined />} loading={loading} onClick={onRun}>
              {loading ? "对局启动中" : "开始对局"}
            </Button>
          </Flex>
          {error ? <Alert type="error" showIcon message="阵容生成失败" description={error} className="prepare-alert" /> : null}
        </Form>
      </section>

      <section className="panel profiles-panel">
        <PanelHead title="AI 玩家" status={`${draft.playerCount} 人`} icon={<TeamOutlined />} />
        <div className="profile-grid" data-testid="level-grid">
          {draft.profiles.map((profile, index) => (
            <PlayerConfigCard
              key={profile.id}
              profile={profile}
              index={index}
              game={draft.game}
              onChange={(patch) => onProfile(index, patch)}
            />
          ))}
        </div>
      </section>
    </main>
  );
}

function PresetChooser({ presets, selected, onSelect }) {
  return (
    <div className="preset-chooser" aria-label="人物预设列表">
      {presets.map((preset) => (
        <button
          key={preset.name}
          type="button"
          className={`preset-option ${preset.name === selected ? "selected" : ""}`}
          onClick={() => onSelect(preset.name)}
        >
          <span className="preset-option-top">
            <Text strong>{preset.name}</Text>
            <Tag>{preset.kind}</Tag>
          </span>
          <Text className="preset-sample">{preset.sample.join("、")}</Text>
          <Text type="secondary" className="preset-setting">
            {preset.setting}
          </Text>
        </button>
      ))}
    </div>
  );
}

function PlayerConfigCard({ profile, index, game, onChange }) {
  return (
    <div className="profile-card">
      <div className="profile-card-head">
        <Input value={profile.name} onChange={(event) => onChange({ name: event.target.value })} />
        <Tag color="cyan">玩家 {index + 1}</Tag>
      </div>
      <Input
        value={profile.persona}
        onChange={(event) => onChange({ persona: event.target.value })}
        className="persona-input"
      />
      <Row gutter={[12, 10]}>
        <Col xs={24} sm={8}>
          <Text type="secondary">等级</Text>
          <Select value={profile.strategy} onChange={(value) => onChange({ strategy: value })} options={levelOptions} />
        </Col>
        <Col xs={24} sm={8}>
          <Text type="secondary">风格</Text>
          {game === "texas_holdem" ? (
            <Select
              value={profile.pokerStyle}
              onChange={(value) => onChange({ pokerStyle: value })}
              options={pokerStyleOptions}
            />
          ) : (
            <Input value={profile.style} onChange={(event) => onChange({ style: event.target.value })} />
          )}
        </Col>
        <Col xs={24} sm={8}>
          <Text type="secondary">戏剧性</Text>
          <Slider
            value={profile.chaos}
            min={1}
            max={5}
            onChange={(value) => onChange({ chaos: value })}
          />
        </Col>
        <Col xs={24} sm={12}>
          <Text type="secondary">爱说话</Text>
          <Slider
            value={profile.talkativeness}
            min={1}
            max={5}
            onChange={(value) => onChange({ talkativeness: value })}
          />
        </Col>
        <Col xs={24} sm={12}>
          <Text type="secondary">会误判</Text>
          <Slider
            value={profile.fallibility}
            min={1}
            max={5}
            onChange={(value) => onChange({ fallibility: value })}
          />
        </Col>
      </Row>
    </div>
  );
}

function LiveRoom({
  draft,
  activeModule,
  runState,
  error,
  liveRun,
  summary,
  loading,
  playerCards,
  selectedPlayerId,
  detailTab,
  thinking,
  onSelectPlayer,
  onDetailTab,
  onBackToPrepare,
  onRun
}) {
  if (!liveRun && !summary) {
    return (
      <main className="live-empty panel">
        <Empty description="还没有开局" />
        <Space>
          <Button icon={<SettingOutlined />} onClick={onBackToPrepare}>
            回到准备室
          </Button>
          <Button type="primary" icon={<PlayCircleOutlined />} onClick={onRun}>
            直接开始
          </Button>
        </Space>
      </main>
    );
  }
  return (
    <main className="live-grid">
      <section className="panel players-panel">
        <PanelHead title="玩家列表" status={`${playerCards.length} 人`} icon={<TeamOutlined />} />
        <div className="player-card-list">
          {playerCards.map((card) => (
            <PlayerLiveCard
              key={card.id}
              card={card}
              selected={card.id === selectedPlayerId}
              onClick={() => onSelectPlayer(card.id)}
              detailTab={detailTab}
              onDetailTab={onDetailTab}
            />
          ))}
        </div>
      </section>

      <section className="panel state-panel">
        <PanelHead
          title="战况"
          status={statusLabel(runState.status)}
          icon={<RadarChartOutlined />}
          extra={
            <Space size={6} wrap>
              <Tag icon={<RobotOutlined />} color="green">AI</Tag>
              <Tag icon={<ThunderboltOutlined />} color="gold">{thinkingLabel(thinking)}</Tag>
              <Tag>{activeModule.label}</Tag>
            </Space>
          }
        />
        <RunStatus state={runState} rosterName={draft.storyTheme} error={error} liveRun={liveRun} />
        <KpiStrip summary={summary} liveRun={liveRun} loading={loading} />
        <CurrentState liveRun={liveRun} summary={summary} />
        <BattleBoard summary={summary} liveRun={liveRun} />
      </section>
    </main>
  );
}

function PlayerLiveCard({ card, selected, onClick, detailTab, onDetailTab }) {
  return (
    <Popover
      trigger="click"
      placement="bottomLeft"
      arrow={false}
      overlayClassName="floating-popover player-popover"
      content={<PlayerDetailContent card={card} detailTab={detailTab} onDetailTab={onDetailTab} />}
    >
      <button className={`player-card ${selected ? "selected" : ""}`} onClick={onClick} type="button">
        <div className="player-card-top">
          <div className="player-name-block">
            <Text strong>{card.shortName || shortDisplayName(card.name)}</Text>
            <Text type="secondary">{card.latestSpeech ? "最近发言" : "等待发言"}</Text>
          </div>
          <Tag color={statusColor(card.status)}>
            {card.status === "思考中" ? `${card.status} ${card.thinkingSeconds}s` : card.status}
          </Tag>
        </div>
        <Text className="card-speech">{card.latestSpeech?.message || "暂无本轮公开发言"}</Text>
      </button>
    </Popover>
  );
}

function PlayerDetailContent({ card, detailTab, onDetailTab }) {
  const [roundFilter, setRoundFilter] = useState("all");
  if (!card) return null;
  const activity = card.activity || [];
  const roundOptions = playerRoundOptions(activity);
  const filtered = activity.filter((entry) => roundFilter === "all" || String(entry.round) === String(roundFilter));
  const data = filtered.filter((entry) => entry.type === detailTab);
  return (
    <div className="player-detail-content" data-testid="observer-feed">
      <Flex align="center" justify="space-between" gap={12} wrap="wrap">
        <Space direction="vertical" size={0}>
          <Text strong>{card.name}</Text>
          <Text type="secondary">{card.style || "自然"} · {card.status}</Text>
        </Space>
        <Segmented
          value={detailTab}
          onChange={onDetailTab}
          options={[
            { label: "发言", value: "speech" },
            { label: "思考", value: "thought" },
            { label: "决策", value: "decision" }
          ]}
        />
      </Flex>
      <Segmented className="round-filter" value={roundFilter} onChange={setRoundFilter} options={roundOptions} />
      <div className="player-detail-meta">
        <StateLine label="身份" value={card.role || "未公开"} />
        <StateLine label="阵营" value={card.side || "未公开"} />
        <StateLine label="理性" value={card.strategy} />
        <StateLine label="戏剧性" value={card.chaos} />
        <StateLine label="话量" value={card.talkativeness} />
        <StateLine label="误判" value={card.fallibility} />
      </div>
      {card.persona ? <Paragraph className="player-persona">{card.persona}</Paragraph> : null}
      <List
        className="detail-list"
        dataSource={data}
        locale={{ emptyText: detailEmptyText(detailTab) }}
        renderItem={(entry) => (
          <List.Item>
            <List.Item.Meta
              title={`第 ${entry.round || "-"} 轮 · ${detailEntryTitle(entry)}`}
              description={entry.text}
            />
          </List.Item>
        )}
      />
    </div>
  );
}

function RunStatus({ state, rosterName, error, liveRun }) {
  if (state.status === "starting" || state.status === "running") {
    const pending = liveRun?.pending;
    const latest = latestEvent(liveRun);
    return (
      <div className="run-status running">
        <Text strong>{state.status === "starting" ? "正在创建对局" : "AI 正在行动"}</Text>
        <Text>阵容：{rosterName}</Text>
        <Text type="secondary">已等待 {state.elapsed} 秒。真实 Codex AI 可能需要几分钟。</Text>
        {latest ? <Text>最新进展：{eventLabel(latest, liveRun)}</Text> : null}
        {pending?.waiting_for?.length ? (
          <Text type="secondary">
            当前等待：{displayNames(pending.waiting_for, liveRun).join("、")}（{actionLabel(pending.action)}）
          </Text>
        ) : null}
        <Progress percent={Math.min(94, 12 + state.elapsed * 2)} showInfo={false} status="active" />
      </div>
    );
  }
  if (state.status === "error") {
    return <Alert type="error" message="对局没有完成" description={error} showIcon className="run-alert" />;
  }
  if (state.status === "complete") {
    return (
      <div className="run-status complete">
        <Text strong>对局已结束</Text>
        <Text>阵容：{rosterName}</Text>
      </div>
    );
  }
  return (
    <div className="run-status idle">
      <Text strong>等待开局</Text>
      <Text type="secondary">从准备室点击“开始对局”。</Text>
    </div>
  );
}

function KpiStrip({ summary, liveRun, loading }) {
  const winner = winnerText(summary);
  const eventCount = summary?.event_count ?? liveRun?.events?.length ?? 0;
  const decisionCount = summary?.decision_count ?? liveRun?.observer_log?.length ?? 0;
  return (
    <div className="metric-grid">
      <div className="metric-cell">
        <Statistic title="胜者" value={loading ? "进行中" : winner} prefix={<CrownOutlined />} />
      </div>
      <div className="metric-cell">
        <Statistic title="决策" value={decisionCount} />
      </div>
      <div className="metric-cell">
        <Statistic title="事件" value={eventCount} />
      </div>
      <div className="metric-cell">
        <Statistic title="比分" value={scoreText(summary, liveRun)} />
      </div>
    </div>
  );
}

function CurrentState({ liveRun, summary }) {
  const publicState = liveRun?.public_state || {};
  const pending = liveRun?.pending || {};
  const currentTeam = publicState.current_team || [];
  return (
    <div className="current-state">
      <StateLine label="阶段" value={phaseLabel(publicState.phase || (summary ? "game_over" : "setup"))} />
      <StateLine label="当前行动" value={actionLabel(pending.action)} />
      <StateLine label="等待" value={displayNames(pending.waiting_for || [], liveRun, summary).join("、") || "无"} />
      <StateLine label="队伍" value={currentTeam.length ? displayNames(currentTeam, liveRun, summary).join("、") : "未组队"} />
    </div>
  );
}

function BattleBoard({ summary, liveRun }) {
  const [roundFilter, setRoundFilter] = useState("all");
  const allTotalItems = liveRun?.events?.length ? liveOverviewItems(liveRun) : summary ? overviewItems(summary) : [];
  const totalItems = filterBattleItemsByRound(allTotalItems, roundFilter);
  const discussionItems = publicDiscussionItems(summary, liveRun, roundFilter);
  const roundOptions = battleRoundOptions(summary, liveRun);
  const discussionTitle = roundFilter === "all" ? "公共讨论区" : `第 ${roundFilter} 轮公共讨论`;
  return (
    <div className="battle-board">
      <div className="battle-column">
        <div className="battle-column-head">
          <Text strong>关键进度</Text>
          <Text type="secondary">{totalItems.length ? `${totalItems.length} 条` : "等待中"}</Text>
        </div>
        <Segmented className="round-filter" value={roundFilter} onChange={setRoundFilter} options={roundOptions} />
        <div className="battle-card-stack">
          {totalItems.length ? (
            totalItems.slice(0, 10).map((item) => (
              <BattleCard
                key={item.key}
                item={item}
                liveRun={liveRun}
                summary={summary}
              />
            ))
          ) : (
            <InlineEmpty text="等待第一条事件" />
          )}
        </div>
      </div>
      <div className="battle-column">
        <div className="battle-column-head">
          <Text strong>{discussionTitle}</Text>
          <Text type="secondary">{discussionItems.length ? `${discussionItems.length} 条` : "暂无发言"}</Text>
        </div>
        <div className="battle-card-stack">
          {discussionItems.length ? (
            discussionItems.slice(0, 10).map((item) => (
              <BattleCard
                key={item.key}
                item={item}
                liveRun={liveRun}
                summary={summary}
              />
            ))
          ) : (
            <InlineEmpty text="这一轮还没有公开发言" />
          )}
        </div>
      </div>
    </div>
  );
}

function BattleCard({ item, liveRun, summary }) {
  return (
    <Popover
      trigger="click"
      placement="leftTop"
      arrow={false}
      overlayClassName="floating-popover battle-popover"
      content={<BattleDetailContent item={item} liveRun={liveRun} summary={summary} />}
    >
      <button className={`battle-card ${item.color || "gray"}`} type="button">
        <span className="battle-card-top">
          <Tag>{item.label || eventKindLabel(item.event?.type) || "进度"}</Tag>
          {item.event?.data?.round || item.round ? <Text type="secondary">第 {item.event?.data?.round || item.round} 轮</Text> : null}
        </span>
        <Text>{item.text}</Text>
      </button>
    </Popover>
  );
}

function BattleDetailContent({ item, liveRun, summary }) {
  const rows = battleDetailRows(item, liveRun, summary);
  const isDiscussion = Boolean(item?.discussion);
  return (
    <div className="battle-detail-content">
      <Flex align="center" justify="space-between" gap={12}>
        <Text strong>{isDiscussion ? "公共讨论详情" : "战况焦点"}</Text>
        <Tag>{isDiscussion ? "含思考" : item ? "已选中" : "无事件"}</Tag>
      </Flex>
      {item ? <Paragraph className="battle-detail-summary">{item.text}</Paragraph> : <InlineEmpty text="点击战况卡片查看细节" />}
      {isDiscussion ? (
        <div className="thought-panel">
          <StateLine label="玩家" value={item.label} />
          <StateLine label="轮次" value={item.round ? `第 ${item.round} 轮` : "未标记"} />
          <StateLine label="决策" value={item.thought?.action ? actionLabel(item.thought.action) : "未记录"} />
          <div className="thought-copy">
            <Text type="secondary">内部思考</Text>
            <Paragraph>{item.thought?.internal_thoughts || "暂无对应思考记录"}</Paragraph>
          </div>
        </div>
      ) : null}
      {rows.length ? (
        <div className="battle-detail-grid">
          {rows.map((row) => (
            <StateLine key={row.label} label={row.label} value={row.value} />
          ))}
        </div>
      ) : null}
    </div>
  );
}

function battleRoundOptions(summary, liveRun) {
  const rounds = new Set();
  (liveRun?.events || []).forEach((event) => {
    if (event?.data?.round) rounds.add(Number(event.data.round));
  });
  (summary?.result?.quest_history || []).forEach((quest) => rounds.add(Number(quest.round)));
  (summary?.result?.vote_history || []).forEach((vote) => rounds.add(Number(vote.round)));
  return [
    { label: "全部", value: "all" },
    ...[...rounds]
      .filter(Boolean)
      .sort((a, b) => a - b)
      .map((round) => ({ label: `第 ${round} 轮`, value: String(round) }))
  ];
}

function filterBattleItemsByRound(items, roundFilter) {
  if (roundFilter === "all") return items;
  return items.filter((item) => String(item.event?.data?.round || item.round || "") === String(roundFilter));
}

function battleDetailRows(item, liveRun, summary) {
  const event = item?.event;
  const data = event?.data || {};
  if (!event) return item?.discussion ? [] : item ? [{ label: "说明", value: item.text }] : [];
  if (event.type === "team_nominated") {
    return [
      { label: "队长", value: displayName(data.leader, liveRun, summary) },
      { label: "队伍", value: shortDisplayNames(data.team || [], liveRun, summary).join("、") || "未组队" },
      { label: "轮次", value: `${data.round}.${data.attempt}` }
    ];
  }
  if (event.type === "team_vote_resolved") {
    return [
      { label: "队伍", value: shortDisplayNames(data.team || [], liveRun, summary).join("、") || "未组队" },
      { label: "赞成", value: data.approve_count ?? 0 },
      { label: "反对", value: data.reject_count ?? 0 }
    ];
  }
  if (event.type === "quest_resolved") {
    return [
      { label: "队伍", value: shortDisplayNames(data.team || [], liveRun, summary).join("、") || "未组队" },
      { label: "结果", value: data.success ? "成功" : "失败" },
      { label: "失败牌", value: data.fail_count ?? 0 }
    ];
  }
  if (event.type === "decision_submitted") {
    return [
      { label: "玩家", value: displayName(data.player, liveRun, summary) },
      { label: "行动", value: actionLabel(data.action) }
    ];
  }
  if (event.type === "assassination_resolved") {
    return [
      { label: "刺客", value: displayName(data.assassin, liveRun, summary) },
      { label: "目标", value: displayName(data.target, liveRun, summary) },
      { label: "胜方", value: winnerSideLabel(data.winner) }
    ];
  }
  if (event.type === "showdown_resolved") {
    return [
      { label: "胜者", value: displayName(data.winner, liveRun, summary) },
      { label: "公共牌", value: (data.community || []).join(" ") || "未公开" }
    ];
  }
  return [
    { label: "类型", value: eventKindLabel(event.type) },
    { label: "序号", value: event.seq }
  ];
}

function playerRoundOptions(activity) {
  const rounds = [...new Set(activity.map((entry) => Number(entry.round)).filter(Boolean))]
    .sort((a, b) => a - b)
    .map((round) => ({ label: `第 ${round} 轮`, value: String(round) }));
  return [{ label: "全部", value: "all" }, ...rounds];
}

function detailEntryTitle(entry) {
  if (entry.type === "speech") return phaseLabel(entry.phase);
  return actionLabel(entry.action);
}

function detailEmptyText(detailTab) {
  if (detailTab === "speech") return "这一轮暂无公开发言";
  if (detailTab === "thought") return "这一轮暂无内部思考";
  return "这一轮暂无决策记录";
}

function eventKindLabel(value) {
  return {
    game_started: "开局",
    hand_started: "发牌",
    team_nominated: "提名",
    discussion_finished: "讨论",
    team_vote_resolved: "投票",
    quest_resolved: "任务",
    decision_submitted: "行动",
    showdown_resolved: "摊牌",
    assassination_resolved: "刺杀"
  }[value];
}

function winnerText(summary) {
  if (!summary) return "未产生";
  if (summary.game === "avalon") return winnerSideLabel(summary.winner);
  return displayName(summary.winner, null, summary);
}

function winnerSideLabel(value) {
  if (value === "blue") return "蓝方";
  if (value === "red") return "红方";
  return value || "未产生";
}

function StateLine({ label, value }) {
  return (
    <div className="state-line">
      <Text type="secondary">{label}</Text>
      <Text>{value}</Text>
    </div>
  );
}

function PanelHead({ title, status, icon, extra }) {
  return (
    <div className="panel-head">
      <Space size={8}>
        {icon || <FireOutlined />}
        <Text strong>{title}</Text>
      </Space>
      <Space size={8} wrap>
        <Tag>{status}</Tag>
        {extra}
      </Space>
    </div>
  );
}

function InlineEmpty({ text }) {
  return (
    <div className="inline-empty">
      <EyeOutlined />
      <Text type="secondary">{text}</Text>
    </div>
  );
}

async function readResponsePayload(response) {
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    return response.json();
  }
  return { error: await response.text() };
}

function createRunId() {
  return `run_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`;
}

function statusLabel(status) {
  if (status === "starting") return "启动中";
  if (status === "running") return "进行中";
  if (status === "complete") return "已结束";
  if (status === "error") return "异常";
  return "未开始";
}

function statusColor(status) {
  if (status === "思考中") return "gold";
  if (status === "已行动") return "green";
  if (status === "收局") return "blue";
  return "default";
}

function thinkingLabel(value) {
  return thinkingOptions.find((option) => option.value === value)?.label ?? value;
}

createRoot(document.getElementById("root")).render(<App />);
