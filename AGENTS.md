# Board Game Arena

在 Codex 会话中游玩桌游。游戏逻辑由 Python 引擎确定性执行；Codex Admin 只负责激活玩家、展示信息、收集决策并提交给引擎。

## 架构

```text
Admin (Codex) ◄──── 文件 I/O / 协议调用 ────► Bridge / Supervisor ◄── subprocess stdio ──► Engine
      │                                           │                                      │
      │ 激活人类玩家或 bot subagent                  │ 管理 engine 进程                         │ 规则、验证、状态
      │ 不计算观察、不过滤私密信息                    │ 崩溃后从 snapshot 重启                    │ 观察、合法行动、胜负
      ▼                                           ▼                                      ▼
Bot Subagents                              current_task.json                      engine/core.py
单局内自行记忆                              current_tasks.json                     engine/games/*.py
读取规则和策略资料                           latest_broadcast.json                 .snapshots/*.json
```

## 职责边界

**Engine** 是游戏事实的唯一来源：

- 洗牌、发牌、角色分配、状态推进。
- 验证所有行动是否合法。
- 计算公开状态、玩家私有观察、合法行动。
- 判定胜负并写入快照。
- 提供 `pending_status` 和 `observe(player)` 查询。

**Bridge / Supervisor** 只管理 engine 进程：

- 启动 `engine/core.py`。
- 将 engine 输出转换成 task/broadcast 文件。
- 将 Admin 写入的决策转发给 engine。
- engine 意外退出时，查找最新 `.snapshots/snapshot_<game>_*.json`，使用 `--restore` 重启。
- 恢复后查询 `pending_status` 和 `observe(player)`，重新写出当前待处理任务。
- 不构建 prompt，不 spawn bot，不参与游戏决策。

**Admin (Codex)** 只做非确定性编排：

- 启动 bridge/supervisor。
- 初始化人类玩家和 bot 玩家。
- 为每个 bot 玩家在单局内复用同一个 subagent。
- 在 bot 激活时，指引它读取规则、角色说明、策略资料和当前 engine observation。
- 向人类玩家展示 engine observation 并等待回复。
- 将玩家返回的 JSON 决策原样提交给 engine。

**Bot Subagent** 是玩家人格和单局记忆的持有者：

- 初始化时读取 `games` 规则资料和 `strategies` 策略资料。
- 单局中依靠自己的对话上下文记忆局势、怀疑对象、推理和风格。
- 只能基于 Admin 提供的 engine observation 做决策。
- 不能要求 Admin 泄露未包含在 observation 中的信息。

## 明确禁止

- Admin 不验证行动合法性。
- Admin 不计算胜负。
- Admin 不自行拼接或过滤私有状态。
- Admin 不透露 engine observation 之外的私有信息。
- Admin 不修改 bot 玩家的 `message` 发言。
- Bridge 不构建 prompt，不激活 subagent，不做策略判断。
- 项目不恢复 bot 记忆、不恢复 subagent 对话、不恢复 Admin 推理状态。

## 引擎协议速查

### Admin / Bridge -> Engine

```json
{"cmd": "init", "game": "avalon", "players": ["A", "B"], "config": {}}
{"cmd": "submit", "player": "A", "decision": {"action": "approve"}, "message": "发言内容"}
{"cmd": "query", "what": "pending_status"}
{"cmd": "query", "what": "observe", "player": "A"}
{"cmd": "query", "what": "public_state"}
{"cmd": "shutdown"}
```

### Engine -> Admin / Bridge

```json
{"type": "action_request", "player": "A", "action": "vote_team", "public": {}, "private": {}, "legal": []}
{"type": "action_requests", "requests": []}
{"type": "observation", "player": "A", "action": "vote_team", "public": {}, "private": {}, "legal": []}
{"type": "info", "data": {"pending_action": "vote_team", "waiting_for": ["A"], "collected": [], "parallel": false}}
{"type": "broadcast", "level": "public", "message": "...", "panels": {}}
{"type": "human_info", "player": "A", "role": "梅林", "side": "blue", "knowledge": {}}
{"type": "game_over", "winner": "blue", "result": {}}
{"type": "error", "message": "..."}
```

## Bridge 文件协议

默认文件目录为项目根目录：

| 文件 | 方向 | 内容 |
|------|------|------|
| `current_task.json` | bridge -> Admin | 单个玩家的 `action_request` |
| `current_tasks.json` | bridge -> Admin | 多个玩家的 `action_requests` 数组 |
| `latest_broadcast.json` | bridge -> Admin | 最新公屏公告 |
| `human_infos.json` | bridge -> Admin | 人类玩家的身份/底牌信息 |
| `bot_decision.json` | Admin -> bridge | 单个玩家决策 `{"decision": {...}, "message": "..."}` |
| `bot_decisions.json` | Admin -> bridge | 多个玩家决策数组 |
| `engine_error.json` | bridge -> Admin | engine 或恢复错误 |

## 启动游戏

当用户说“玩 X”或“来一局 X”：

1. 检查 `engine/games/X.py` 是否存在。
2. 如果不存在，询问用户是否允许联网查规则并新增游戏引擎和规则文件。
3. 如果存在，读取对应规则资料：
   - 阿瓦隆：`阿瓦隆/rules.md`、`阿瓦隆/roles.md`
   - 德州：`德州/rules.md`、`德州/roles.md`
4. 询问配置：
   - 几个玩家。
   - 用户参与还是纯观战。
   - 每个 AI 玩家的 `strategy` 和 `chaos`。
   - 德州扑克额外询问 `style`。
5. 优先使用 `acrpg` CLI 创建配置。用户说“纯 bot / 纯 AI / 观战”时，默认使用真实 Codex subagent；脚本 bot 只用于测试、烟测或用户明确要求快速模拟：

```powershell
python -m acrpg list-games
python -m acrpg init-config --game avalon --players A B C D E F --session-dir sessions\demo
python -m acrpg run --game avalon --players AI-1 AI-2 AI-3 AI-4 AI-5 AI-6 --backend codex-file --session-dir sessions\avalon-codex
python -m acrpg run --game avalon --players AI-1 AI-2 AI-3 AI-4 AI-5 AI-6 --script-ai --session-dir sessions\avalon-smoke --seed 20260612
python -m acrpg game-info --game avalon --json
```

`acrpg run` 默认等价于 `--backend codex-file`，用于真实 Codex subagent 编排。`--script-ai` 和兼容保留的 `--pure-ai` 等价于 `--backend mock`，只用于测试/烟测/回归，不作为玩家请求“纯 bot”时的默认执行方式。

脚本 bot 烟测会自动生成：

```text
sessions/<session>/
  players.json
  config.json
  status.json
  events.jsonl
  replay.json
  game_summary.json
  observations/
  decisions/
```

真实 Codex subagent 编排会生成：

```text
sessions/<session>/
  subagents/<player>/init_prompt.md
  subagents/registry.json
  subagent_requests/*.json
  subagent_responses/*.json
```

Python runner 不直接调用 Codex subagent 工具。Admin 读取 `subagent_requests/*.json`，把同一玩家的 request 发给同一个持久化 subagent，然后用下面的命令写回 response，避免 PowerShell JSON 转义和 BOM 问题：

```powershell
python -m acrpg pending --session-dir sessions\avalon-codex
python -m acrpg submit-subagent-response --request-file sessions\avalon-codex\subagent_requests\0001_AI-1.json --response-file .\bot_response.json
```

runner 会先做 JSON 结构校验；结构错误或 engine 拒绝行动时，会为同一玩家生成带 `retry` 字段的新 request，由 Admin 继续发给同一个 subagent。

终局后用 CLI 输出标准战报：

```powershell
python -m acrpg summarize --session-dir sessions\avalon-demo
```

6. 如果需要使用底层 bridge，启动 bridge：

```bash
python engine/bridge.py --game avalon \
  --players '["A","B","C","D","E"]' \
  --config '{"is_human":{"A":true},"strategies":{},"chaos_values":{},"styles":{}}'
```

Windows PowerShell 下不建议手写复杂 JSON 参数，也不要依赖 PowerShell 7 才支持的 `utf8NoBOM`。优先用 `acrpg` 生成配置文件：

```powershell
python -m acrpg init-config --game avalon --players A B C D E F --session-dir sessions\demo
python engine\bridge.py --game avalon --players-file sessions\demo\players.json --config-file sessions\demo\config.json
```

如果从 `%TEMP%` 或其他仓库外脚本导入 `engine.bridge`，必须先设置 `PYTHONPATH`：

```powershell
$env:PYTHONPATH = "C:\GITHUB\acrpg"
python $env:TEMP\acrpg_start_avalon.py
```

7. Admin 为每个 bot 玩家创建或复用本局 subagent，并发送初始化指引：
   - 玩家名。
   - 游戏名。
   - 规则文件路径。
   - 策略文件路径。
   - `strategy`、`chaos`、`style`。
   - 所有事实必须来自 engine observation。
7. 游戏循环中，Admin 读取 task，激活对应玩家，收集 JSON 决策并写回决策文件。

## 玩家配置

统一配置键：

```json
{
  "is_human": {"A": true},
  "strategies": {"Bot1": 3},
  "chaos_values": {"Bot1": 1},
  "styles": {"Bot1": "TAG"}
}
```

`strategy` 范围为 1-5。`chaos` 范围为 1-5。德州扑克 `style` 可为 `TAG`、`LAG`、`Rock`、`Maniac`、`Calling Station`。

默认所有 bot `chaos=1`。例外上限：

- `chaos` 4-5：最多 1 人。
- `chaos` 3 及以上：最多 2 人。
- 其余玩家必须 `chaos <= 2`。

## 策略资料

bot 初始化时应读取对应文件：

```text
strategies/
  avalon/
    level_1.md
    level_2.md
    level_3.md
    level_4.md
    level_5.md
  texas_holdem/
    level_1.md
    level_2.md
    level_3.md
    level_4.md
    level_5.md
    styles/
      TAG.md
      LAG.md
      Rock.md
      Maniac.md
      Calling Station.md
```

这些文件是开局知识资料，不是记忆存档。bot 的单局记忆由 subagent 对话上下文维护。

## 崩溃恢复

当前恢复目标只覆盖 engine：

- engine 在 `init` 和每次成功 `submit` 后写快照。
- bridge 发现 engine 进程退出后，从最新兼容快照重启。
- bridge 恢复后查询 `pending_status` 和 `observe(player)`，继续当前待行动任务。
- 如果 engine 在处理一次 submit 中途崩溃，该 submit 视为未确认；Admin 可重新激活同一玩家并再次提交。
- 不恢复 bot 对话、bot 记忆或 Admin 内部推理。

## 公屏展示

Admin 应在以下时机展示 engine 提供的公屏信息：

- 每轮讨论后展示聊天面板。
- 每轮投票后展示投票结果。
- 每轮任务后展示任务结果和比分。
- 游戏结束后展示 engine 给出的最终结果。

## 添加新游戏

1. 在 `engine/games/` 创建 `game_name.py`。
2. 实现 `Game(BaseGame)`：`init`、`handle`、`query`、`dump`、`load`。
3. 支持 `query("pending_status")` 和 `query("observe", player=...)`。
4. 在游戏规则目录创建 `rules.md` 和 `roles.md`。
5. 在 `strategies/<game>/` 添加不同等级策略资料。
6. 在 `acrpg/game_mods.py` 注册 game mod 元数据：engine 模块、规则资源、策略目录、人数范围、必须查询接口。
