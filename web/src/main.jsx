import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import "antd/dist/reset.css";
import {
  Alert,
  Badge,
  Button,
  Card,
  Col,
  ConfigProvider,
  Divider,
  Flex,
  Form,
  Input,
  InputNumber,
  List,
  Progress,
  Row,
  Segmented,
  Select,
  Space,
  Statistic,
  Tag,
  Timeline,
  Typography,
  theme
} from "antd";
import {
  ControlOutlined,
  EyeOutlined,
  FireOutlined,
  PlayCircleOutlined,
  ReloadOutlined,
  RobotOutlined,
  ThunderboltOutlined
} from "@ant-design/icons";
import "./styles.css";

const { Title, Text, Paragraph } = Typography;

const levelOptions = [1, 2, 3, 4, 5].map((value) => ({
  label: `Lv ${value}`,
  value
}));

function App() {
  const [game, setGame] = useState("avalon");
  const [seed, setSeed] = useState(123);
  const [playerCount, setPlayerCount] = useState(5);
  const [levels, setLevels] = useState([3, 3, 3, 3, 3]);
  const [backend, setBackend] = useState("mock");
  const [model, setModel] = useState("gpt-5.5");
  const [thinking, setThinking] = useState("xhigh");
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const visibleLevels = useMemo(() => levels.slice(0, playerCount), [levels, playerCount]);
  const allowedPlayerOptions = useMemo(() => {
    const range = game === "avalon" ? [5, 6, 7, 8, 9, 10] : [2, 3, 4, 5, 6, 7, 8, 9, 10];
    return range.map((value) => ({ label: `${value}`, value }));
  }, [game]);

  useEffect(() => {
    if (game === "avalon" && playerCount < 5) updatePlayerCount(5);
  }, [game, playerCount]);

  function updatePlayerCount(nextCount) {
    setPlayerCount(nextCount);
    setLevels((current) => {
      const next = current.slice(0, nextCount);
      while (next.length < nextCount) next.push(3);
      return next;
    });
  }

  function updateLevel(index, value) {
    setLevels((current) => current.map((level, itemIndex) => (itemIndex === index ? value : level)));
  }

  function randomizeLevels() {
    setLevels(Array.from({ length: playerCount }, () => Math.floor(Math.random() * 5) + 1));
  }

  async function runGame() {
    setLoading(true);
    setError("");
    setSummary(null);
    try {
      const params = new URLSearchParams({
        game,
        seed: String(seed ?? ""),
        players: String(playerCount),
        levels: visibleLevels.join(","),
        backend,
        model,
        thinking
      });
      const response = await fetch(`/api/smoke?${params.toString()}`);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      setSummary(await response.json());
    } catch (runError) {
      setError(String(runError));
    } finally {
      setLoading(false);
    }
  }

  return (
    <ConfigProvider
      theme={{
        algorithm: theme.defaultAlgorithm,
        token: {
          colorPrimary: "#1f6feb",
          colorSuccess: "#2e7d32",
          colorWarning: "#b7791f",
          colorError: "#b42318",
          borderRadius: 8,
          fontFamily:
            "ui-sans-serif, -apple-system, BlinkMacSystemFont, \"Segoe UI\", sans-serif"
        },
        components: {
          Card: { headerBg: "#ffffff" },
          Button: { controlHeight: 38 }
        }
      }}
    >
      <div className="app-shell" data-testid="command-center">
        <header className="hero">
          <div>
            <Text className="eyebrow">ACRPG OPERATIONS</Text>
            <Title level={1}>Avalon Control Room</Title>
            <Paragraph>
              Configure AI seats, run deterministic games, and inspect public speech beside private spectator thoughts.
            </Paragraph>
          </div>
          <Space wrap size={10}>
            <Tag icon={<RobotOutlined />} color="blue">
              {game === "avalon" ? "Avalon" : "Texas Hold'em"}
            </Tag>
            <Tag icon={<ThunderboltOutlined />} color="gold">
              {thinking}
            </Tag>
            <Tag icon={<EyeOutlined />} color="purple">
              Observer enabled
            </Tag>
            <Tag icon={<ControlOutlined />} color={backend === "codex-cli" ? "green" : "default"}>
              {backend === "codex-cli" ? "Codex CLI" : "Mock AI"}
            </Tag>
          </Space>
        </header>

        <main className="control-layout">
          <aside className="control-column">
            <Card title="Game Setup" className="surface-card">
              <Form layout="vertical">
                <Form.Item label="Game">
                  <Segmented
                    block
                    value={game}
                    onChange={setGame}
                    options={[
                      { label: "Avalon", value: "avalon" },
                      { label: "Texas", value: "texas_holdem" }
                    ]}
                  />
                </Form.Item>
                <Row gutter={12}>
                  <Col span={12}>
                    <Form.Item label="Seed">
                      <InputNumber value={seed} onChange={setSeed} min={0} className="full-width" />
                    </Form.Item>
                  </Col>
                  <Col span={12}>
                    <Form.Item label="Players">
                      <Select value={playerCount} onChange={updatePlayerCount} options={allowedPlayerOptions} />
                    </Form.Item>
                  </Col>
                </Row>
                <Form.Item label="Run mode">
                  <Segmented
                    block
                    data-testid="backend-mode"
                    value={backend}
                    onChange={setBackend}
                    options={[
                      { label: "Mock", value: "mock" },
                      { label: "Codex CLI", value: "codex-cli" }
                    ]}
                  />
                </Form.Item>
                <Form.Item label="Codex model">
                  <Input value={model} onChange={(event) => setModel(event.target.value)} />
                </Form.Item>
                <Form.Item label="Thinking effort">
                  <Select
                    value={thinking}
                    onChange={setThinking}
                    options={["low", "medium", "high", "xhigh"].map((value) => ({ label: value, value }))}
                  />
                </Form.Item>
                <Flex gap={10} wrap="wrap">
                  <Button icon={<ReloadOutlined />} onClick={randomizeLevels}>
                    Randomize levels
                  </Button>
                  <Button type="primary" icon={<PlayCircleOutlined />} loading={loading} onClick={runGame}>
                    Run game
                  </Button>
                </Flex>
              </Form>
            </Card>

            <Card title="AI Seats" className="surface-card" data-testid="level-grid">
              <div className="seat-grid">
                {visibleLevels.map((level, index) => (
                  <div className="seat-row" key={`P${index + 1}`}>
                    <div>
                      <Text strong>{`P${index + 1}`}</Text>
                      <Text type="secondary"> AI player</Text>
                    </div>
                    <Select
                      value={level}
                      onChange={(value) => updateLevel(index, value)}
                      options={levelOptions}
                      className="level-select"
                    />
                  </div>
                ))}
              </div>
            </Card>
          </aside>

          <section className="dashboard-column">
            {error ? <Alert type="error" message="Run failed" description={error} showIcon /> : null}
            <KpiStrip summary={summary} loading={loading} />
            <BattleOverview summary={summary} />
            <Row gutter={[16, 16]}>
              <Col xs={24} xl={12}>
                <SpeechFeed summary={summary} />
              </Col>
              <Col xs={24} xl={12}>
                <ObserverFeed summary={summary} />
              </Col>
            </Row>
          </section>
        </main>
      </div>
    </ConfigProvider>
  );
}

function KpiStrip({ summary, loading }) {
  const winner = summary?.winner ?? "Pending";
  const eventCount = summary?.event_count ?? 0;
  const decisionCount = summary?.decision_count ?? 0;
  const score = summary?.result?.score;
  return (
    <Row gutter={[16, 16]}>
      <Col xs={24} md={8}>
        <Card className="kpi-card">
          <Statistic title="Winner" value={loading ? "Running" : winner} prefix={<FireOutlined />} />
        </Card>
      </Col>
      <Col xs={24} md={8}>
        <Card className="kpi-card">
          <Statistic title="Decisions" value={decisionCount} />
        </Card>
      </Col>
      <Col xs={24} md={8}>
        <Card className="kpi-card">
          <Statistic title="Events" value={eventCount} />
        </Card>
      </Col>
      {score ? (
        <Col span={24}>
          <Card className="score-card">
            <Flex justify="space-between" align="center" gap={16}>
              <Text strong>Score pressure</Text>
              <Text>{`Blue ${score.blue ?? 0} / Red ${score.red ?? 0}`}</Text>
            </Flex>
            <Progress percent={Math.round(((score.blue ?? 0) / 3) * 100)} showInfo={false} strokeColor="#2e7d32" />
            <Progress percent={Math.round(((score.red ?? 0) / 3) * 100)} showInfo={false} strokeColor="#b42318" />
          </Card>
        </Col>
      ) : null}
    </Row>
  );
}

function BattleOverview({ summary }) {
  const result = summary?.result;
  const items = result ? overviewItems(summary) : [];
  return (
    <Card
      className="surface-card"
      title={
        <Space>
          <ControlOutlined />
          <span>Battle Status</span>
        </Space>
      }
      extra={summary ? <Badge status="success" text="Finished" /> : <Badge status="default" text="Idle" />}
      data-testid="battle-status"
    >
      {result ? (
        <Timeline items={items} />
      ) : (
        <EmptyState text="Run a game to populate quest, vote, and showdown information." />
      )}
    </Card>
  );
}

function SpeechFeed({ summary }) {
  const chat = summary?.result?.chat_log ?? [];
  const data = chat.filter((entry) => entry.message).slice(-28).reverse();
  return (
    <Card title="Public Speech" className="surface-card">
      {data.length ? (
        <List
          dataSource={data}
          renderItem={(entry) => (
            <List.Item>
              <List.Item.Meta
                avatar={<Tag color="blue">{entry.player}</Tag>}
                title={<Text>{entry.message}</Text>}
                description={`${entry.phase} · round ${entry.round}`}
              />
            </List.Item>
          )}
        />
      ) : (
        <EmptyState text="Public statements will appear here." />
      )}
    </Card>
  );
}

function ObserverFeed({ summary }) {
  const thoughts = summary?.observer_log?.slice(-32).reverse() ?? [];
  return (
    <Card title="Observer Thoughts" className="surface-card" data-testid="observer-feed">
      {thoughts.length ? (
        <List
          dataSource={thoughts}
          renderItem={(entry) => (
            <List.Item>
              <List.Item.Meta
                avatar={<Tag color="purple">{entry.player}</Tag>}
                title={
                  <Space wrap>
                    <Text strong>{entry.action}</Text>
                    <Tag>{entry.public_message || "silent"}</Tag>
                  </Space>
                }
                description={<Text>{entry.internal_thoughts}</Text>}
              />
            </List.Item>
          )}
        />
      ) : (
        <EmptyState text="Private NPC reasoning will appear here for the observer." />
      )}
    </Card>
  );
}

function overviewItems(summary) {
  const result = summary.result;
  if (summary.game === "texas_holdem") {
    return [
      { color: "blue", children: `Community: ${result.community.join(" ")}` },
      { color: "green", children: `Winner: ${result.winner}` },
      { color: "gray", children: `Reason: ${result.reason}` }
    ];
  }
  return [
    { color: result.winner === "blue" ? "green" : "red", children: `Result: ${result.reason}` },
    ...result.quest_history.map((quest) => ({
      color: quest.success ? "green" : "red",
      children: `Quest ${quest.round}: ${quest.team.join(", ")} · ${quest.success ? "success" : "failed"} · ${quest.fail_count} fail`
    })),
    ...result.vote_history.map((vote) => ({
      color: "blue",
      children: `Vote R${vote.round}.${vote.attempt}: ${vote.approve_count} approve / ${vote.reject_count} reject`
    }))
  ];
}

function EmptyState({ text }) {
  return (
    <div className="empty-state">
      <Text type="secondary">{text}</Text>
    </div>
  );
}

createRoot(document.getElementById("root")).render(<App />);
