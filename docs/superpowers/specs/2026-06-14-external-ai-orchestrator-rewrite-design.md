# ACRPG External AI Orchestrator Rewrite Design

日期：2026-06-14

## 目标

把 ACRPG 从“Codex 会话内的桌游编排实验”重构成一个独立运行的桌游框架。框架自身负责确定性开局、规则推进、权限隔离、会话保存、UI 展示和 AI 进程管理；Codex 只作为外部 AI 玩家进程存在，不再承担 Admin/Bridge 职责。

第一版目标是可本地运行：

- `acrpg serve` 启动 Web 服务。
- 浏览器中创建一局阿瓦隆。
- 支持人类玩家、mock AI 玩家、外部 Codex CLI AI 玩家。
- 每个 AI 玩家是独立进程，有自己的工作目录、记忆和上下文。
- AI 玩家只能通过受控 player gateway 查询自己的可见状态。
- 游戏结束后生成事件流、快照、回放和战报。

## 非目标

- 不兼容旧的 `engine/bridge.py` 文件协议。
- 不保留 Codex Admin 手动激活 subagent 的模式。
- 不把历史 `sessions/` 作为新版数据模型的兼容输入。
- 不在第一版实现远程多人联机、账号系统或云端部署。
- 不让 AI 玩家直接读取项目根目录或全局 session 文件。

## 架构

```text
Web UI
  |
  v
ACRPG Server
  |
  |-- Orchestrator
  |     创建游戏、推进回合、通知玩家、处理超时和重试
  |
  |-- Game Engine
  |     纯确定性规则、状态推进、合法性验证、胜负判定
  |
  |-- Session Store
  |     事件流、快照、玩家配置、决策记录、回放、战报
  |
  |-- Player Gateway
  |     按玩家权限提供 view/events/legal-actions/submit 接口
  |
  |-- Worker Manager
        管理 mock worker 和 Codex CLI worker 生命周期
```

关键边界：

- Engine 是规则事实的唯一来源。
- Orchestrator 可以推进流程，但不能伪造玩家私有信息。
- Gateway 是玩家访问状态的唯一入口。
- Worker 只能通过 gateway token 查询状态和提交行动。
- UI 只展示 server 推送的公开状态和人类玩家私有视角。

## Observation 设计

旧设计把完整 observation 从 Admin 推给 bot。新版保留“玩家视角”概念，但改成主动查询 API：

```text
orchestrator -> worker:
  your_turn(session_id, player_id, request_id, action, deadline)

worker -> gateway:
  get_view(token, request_id)
  get_events(token, since_seq)
  get_legal_actions(token, request_id)
  submit(token, request_id, decision, message)
```

`view` 是按玩家权限生成的当前视角，不是全局状态：

- 公共牌桌/局势。
- 该玩家私有身份、手牌或阵营信息。
- 当前待行动类型。
- 可选的 UI 展示提示。
- 不包含其他玩家私有信息、引擎内部随机种子、完整快照或未公开结果。

这样 AI 可以自己查询、回看、思考和提交，行为更像真实玩家。

## 目录结构

重构后目录：

```text
acrpg/
  core/
    ids.py
    events.py
    game.py
    snapshots.py
    types.py
  games/
    avalon/
      game.py
      rules.md
      roles.md
    texas_holdem/
      game.py
      rules.md
      roles.md
  server/
    app.py
    gateway.py
    orchestrator.py
    sessions.py
    event_stream.py
  workers/
    base.py
    codex_cli.py
    mock.py
    manager.py
  cli/
    main.py
    player.py
    admin.py
web/
  index.html
  styles.css
  app.js
tests/
```

旧版运行产物、缓存和日志不再进入版本库。新版 `.gitignore` 默认忽略：

- `sessions/`
- `.snapshots/`
- `.game_observations/`
- `__pycache__/`
- `*.pyc`
- `*.log`
- frontend build/cache 目录

## Game Engine 协议

每个游戏模块实现统一接口：

```python
class Game:
    def start(self, players: list[PlayerConfig], config: dict, seed: int | None) -> EngineResult: ...
    def pending(self) -> PendingState: ...
    def view_for(self, player_id: str, request_id: str | None = None) -> PlayerView: ...
    def legal_actions(self, player_id: str, request_id: str) -> list[ActionSpec]: ...
    def submit(self, player_id: str, request_id: str, decision: dict, message: str) -> EngineResult: ...
    def public_state(self) -> PublicState: ...
    def snapshot(self) -> dict: ...
    @classmethod
    def restore(cls, snapshot: dict) -> "Game": ...
```

Engine 返回结构化结果：

- `events`: 新增公共事件或私有事件。
- `pending`: 当前等待哪些玩家行动。
- `game_over`: 终局结果。
- `errors`: 非法行动、过期 request、状态不匹配。

Engine 不启动 AI，不写 UI，不管理进程。

## Session Store

每局游戏一个 session 目录：

```text
sessions/<session_id>/
  manifest.json
  players.json
  events.jsonl
  snapshot.json
  summary.json
  replay.json
  workers/
    <player_id>/
      workspace/
      logs/
```

`events.jsonl` 是主审计日志。所有 UI 展示、回放和战报都从事件流派生。`snapshot.json` 用于恢复运行中的 game engine，不作为玩家可读资料。

## Player Gateway

Gateway 提供两套入口：

1. Server 内部 Python API，供 orchestrator 和 worker manager 调用。
2. CLI 命令，供外部 Codex CLI 玩家安全查询。

玩家侧命令示例：

```powershell
acrpg player view --token <token> --request-id <request>
acrpg player events --token <token> --since <seq>
acrpg player legal-actions --token <token> --request-id <request>
acrpg player submit --token <token> --request-id <request> --response response.json
```

Token 绑定 `session_id + player_id + worker_id`。Gateway 验证 token 后只返回该玩家可见数据。

## Worker Manager

Worker 类型：

- `mock`: 测试和 smoke run 使用， deterministic 或半随机。
- `codex-cli`: 启动真实 Codex CLI，作为长期运行的玩家进程。
- `human`: 不启动进程，等待 UI 输入。

每个 worker 只收到：

- 初始化 prompt。
- 规则资料路径或拷贝。
- 策略资料路径或拷贝。
- player gateway 命令说明。
- 自己的 token。
- `your_turn` 通知。

每个 Codex CLI worker 使用独立 workspace，不能直接读取全局 session。Worker 的私有思考留在自身上下文或 workspace memory 文件中；公开发言只来自 submit 的 `message` 字段。

## Orchestrator 流程

开局：

1. 接收 UI/CLI 配置。
2. 创建 session。
3. 初始化 game engine。
4. 创建 player tokens。
5. 启动需要的 workers。
6. 写入初始 events 和 snapshot。
7. 广播 UI 状态。

回合：

1. 查询 engine pending。
2. 对 human 玩家推送 UI action request。
3. 对 AI 玩家发送 `your_turn`。
4. 等待 submit。
5. 把 decision 交给 engine。
6. 写 events 和 snapshot。
7. 广播 UI 更新。
8. 如果 engine 拒绝行动，向同一玩家发 retry。
9. 如果超时，按配置重试、跳过或结束 session。

终局：

1. 写 `summary.json`。
2. 写 `replay.json`。
3. 关闭 workers。
4. UI 展示最终战报。

## Web UI

第一版 UI 是工具型桌游桌面，不做营销页：

- 创建游戏：选择游戏、玩家数、玩家类型、策略等级、chaos、seed。
- 游戏桌：公屏事件、玩家列表、当前阶段、投票/任务结果。
- 人类行动面板：只显示当前用户可选行动。
- AI 状态：显示 waiting/thinking/submitted/retry/error。
- 回放/战报：终局后展示关键事件和结果。

第一版使用 Python 标准库 HTTP server 和静态 HTML/CSS/JS，减少重构期依赖和构建步骤。UI 不承担规则判断；所有合法行动来自 gateway。

## 错误处理

- JSON 结构错误：gateway 拒绝并返回 retry。
- 非法行动：engine 拒绝，orchestrator 生成 retry。
- Worker 超时：记录事件，按 session 配置重试或失败。
- Worker 进程退出：worker manager 可重启并重新发送初始化资料和当前 turn。
- Server 重启：从 `snapshot.json` 恢复 engine，从 events 恢复 UI 状态；不承诺恢复 Codex CLI 对话上下文。
- Token 越权：gateway 返回权限错误并记录安全事件。

## 测试策略

必须覆盖：

- Avalon engine 可完整跑完一局 mock 游戏。
- Gateway 不泄露其他玩家私有信息。
- Gateway 拒绝错误 token、错误 request、过期 submit。
- Orchestrator 能处理 AI 正常提交、非法提交、超时和 retry。
- Session events/snapshot/replay 能一致生成。
- Web API 能创建 session、订阅事件、提交 human 行动。
- CLI `acrpg player ...` 命令能通过 token 查询和提交。

第一版用 mock worker 做端到端测试；Codex CLI worker 做可选集成测试，因为它依赖本机 Codex 安装和账户状态。

## 迁移策略

这次是重写，不做兼容迁移。保留和迁移的资产：

- 阿瓦隆、德州扑克规则资料。
- 策略资料。
- 可复用的游戏规则思路。
- 有价值的测试场景。

废弃：

- `engine/bridge.py`
- Codex Admin skill 编排作为主路径。
- `FileSubagentBackend`
- `subagent_requests/subagent_responses` 文件协议作为主通信机制。
- 历史 session 目录作为版本库内容。

## 验收标准

完成后：

- `python -m unittest discover -v` 通过。
- `acrpg serve` 能启动本地服务。
- Web UI 能创建并运行一局 Avalon mock AI 游戏到终局。
- Gateway 权限测试证明 AI 不能读取其他玩家私有信息。
- Codex CLI worker 至少能被 worker manager 启动并收到初始化/turn 通知；如果本机 CLI 协议限制导致自动交互不可用，系统必须保留清晰的 adapter 边界和错误提示。

