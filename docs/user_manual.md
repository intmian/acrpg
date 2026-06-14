# ACRPG 用户说明书

ACRPG 是一个本地 Web 桌游运行器。Python 引擎负责规则、发牌、身份、合法行动校验和胜负判断；AI 玩家只通过自己的玩家视角决策。管理员和观战者可以看到战况、公共发言，以及 AI 的内部想法。

当前版本不需要桌面端程序。

## 启动 Web

```bash
python3 -m acrpg serve --host 127.0.0.1 --port 8765
```

浏览器打开：

```text
http://127.0.0.1:8765
```

Web 控制台使用 React + Ant Design 构建，可以直接运行已构建的 `web/dist`。前端是中文桌游房间界面，主标题为 `acrpg`，通过准备室里的模块切换进入 Avalon 或 Texas Hold'em。

开发前端时使用：

```bash
npm install
npm run build
```

## Web 当前功能

- 顶部区分 `准备室` 和 `对局现场`：配置都在准备室，玩家卡片和战况都在对局现场。
- 选择游戏：Avalon 或 Texas Hold'em。
- 每次打开页面都会随机生成人物阵容、设定说明、seed、AI 等级、戏剧性、话量、误判倾向、玩家名字和人格。
- 人物预设会实时更新玩家姓名、人格、整体语气和公开设定，例如 `三国人物谱`、`现实领袖人物谱`、`暮星城邦十席`。
- `Codex 生成阵容` 会调用本机 Codex CLI 生成新的阵容 JSON；生成结果仍然只是开局配置，不改变引擎规则。
- 配置玩家数：Avalon 支持 5 到 10 人；Texas Hold'em 支持 2 到 10 人。
- 为每个 AI 玩家设置 Level 1 到 Level 5。
- 为每个 AI 玩家设置 `chaos` 戏剧性、说话多少、推理误判倾向、风格和人格描述。
- 一键随机生成 AI 参数。
- 配置 AI 模型和思考强度：默认 `medium`，可选 `low`、`high`、`xhigh`。
- 启动对局后立即切到对局现场，通过后台轮询展示实时状态。
- 运行中显示创建/行动状态、阵容、等待秒数、当前等待玩家和进度提示，避免长时间等待时看起来没有反应。
- 左侧玩家卡片显示名字、状态、思考时间、最新发言、等级、戏剧性、话量和误判倾向。
- 点击玩家卡片可以查看该 AI 的历史发言和内部思考。
- 右侧战况显示胜者/决策/事件/比分、当前阶段、等待玩家、双列战况卡片和可点击战况焦点。

Web UI 的用户概念只有 AI，不展示内部测试后端。点击运行会使用 Codex CLI AI；如果本机没有安装 `codex` 命令，后端会返回 JSON 错误并在界面显示明确原因。

## 命令行对局

快速 Avalon 内部脚本 AI 对局：

```bash
python3 -m acrpg smoke --game avalon --players 5 --seed 123
```

快速 Texas 内部脚本 AI 对局：

```bash
python3 -m acrpg smoke --game texas_holdem --players 4 --seed 123
```

指定 AI 等级：

```bash
python3 -m acrpg smoke --game avalon --players 6 --levels 1,2,3,4,5,2 --seed 123
```

指定玩家画像：

```bash
python3 -m acrpg smoke --game avalon --players 5 --seed 123 \
  --names '诸葛亮|周瑜|鲁肃|曹操|庞统' \
  --levels 5,4,3,5,4 \
  --chaos 1,2,1,3,2 \
  --talk 4,4,3,4,3 \
  --fallibility 1,2,2,2,2
```

真实 Codex CLI Avalon 对局：

```bash
python3 -m acrpg smoke --game avalon --players 5 --backend codex-cli --seed 124 --model gpt-5.5 --thinking medium
```

真实 Codex CLI Texas 对局：

```bash
python3 -m acrpg smoke --game texas_holdem --players 2 --backend codex-cli --seed 321 --model gpt-5.5 --thinking low
```

内部脚本 AI 只用于测试、烟测和回归，不作为 Web UI 的用户可见运行模式。

## 当前游戏能力

Avalon 已支持：

- 5 到 10 名玩家。
- 自动分配角色、阵营、队长和任务人数。
- 组队、讨论、投票、任务牌、刺杀梅林。
- 每个玩家独立私有观察。
- 合法行动校验、比分、胜负和终局战报。

Texas Hold'em 当前支持：

- 2 到 10 名玩家。
- 洗牌、发手牌、发 5 张公共牌。
- 玩家选择 `check` 或 `fold`。
- 七选五牌型比较和摊牌胜者判定。
- 观战展示公共牌、玩家手牌结果和内部想法。

Texas 目前是单手牌摊牌验证引擎，还不是完整无限注下注街实现。

## Codex CLI 运行模式

`codex-cli` 后端会为每个 AI 玩家创建独立 worker 工作目录，并通过 `codex exec` 请求结构化 JSON 决策。管理员配置会传入命令：

```text
codex exec --model <model> -c model_reasoning_effort="<thinking>"
```

同一批并行动作会并发启动多个 Codex CLI 进程，例如 Avalon 的讨论、投票和任务牌阶段。

Codex 通信、结构化输出、工作区隔离和执行错误包装属于 `acrpg/core/bot.py` 的通用能力。具体游戏模块负责告诉 AI 该读哪些规则/策略文件、如何组织 prompt、以及内部脚本 AI 如何完成测试决策。

玩家姓名、公开人格、风格、策略等级、戏剧性、话量和误判倾向会进入玩家公开资料。引擎仍只负责保存和公开这些通用玩家资料，不从中推导业务策略；阿瓦隆和德州模块各自决定如何把这些资料写进 AI prompt。

阿瓦隆模块的 AI prompt 约束蓝方隐藏身份：梅林不能直接暴露夜间信息，帕西瓦尔避免过早暴露两名候选人，忠臣只基于公开信息推理；红方则要混入公开逻辑，不暴露阵营协作。

## 观战信息

观战面板会展示：

- 胜者和终局原因。
- 决策次数和事件数。
- Avalon 任务历史、投票历史和比分。
- Texas 公共牌和摊牌结果。
- 玩家卡片、实时状态、最新公开发言。
- 点击玩家后的历史公开发言和内部想法。

内部想法只写入管理员观战日志，不会进入普通玩家可见事件流。

## 玩家隔离命令

创建一局并停在初始待行动状态：

```bash
python3 -m acrpg smoke --seed 123 --stop-after-start
```

查看玩家视角：

```bash
python3 -m acrpg player view --token <token>
```

查看玩家可见事件：

```bash
python3 -m acrpg player events --token <token> --since 0
```

查看合法行动：

```bash
python3 -m acrpg player legal-actions --token <token> --request-id <request_id>
```

提交决策：

```bash
python3 -m acrpg player submit --token <token> --request-id <request_id> --response-file response.json
```

`response.json` 示例：

```json
{
  "decision": {
    "action": "approve"
  },
  "message": "我同意这个队伍。",
  "thoughts": "这个队伍里有我想观察的人。"
}
```

## 会话文件

每局游戏写入：

```text
sessions/<session_id>/
```

主要文件：

| 文件 | 用途 |
|------|------|
| `manifest.json` | 会话元数据、seed、玩家 token |
| `players.json` | 玩家配置 |
| `snapshot.json` | 引擎快照 |
| `events.jsonl` | 玩家可见事件流 |
| `observer_log.jsonl` | 管理员观战日志，包含公共发言和内部想法 |
| `summary.json` | 终局战报 |
| `replay.json` | 战报、事件流和观战日志 |

## Web API

网页启动真实 AI 对局使用异步 API：

```text
GET /api/run/start?...&run_id=<id>
GET /api/runs/<id>
```

`/api/run/start` 会立即返回 `{ "run_id": "...", "status": "started" }`，后台继续执行对局。`/api/runs/<id>` 返回 `status`、`players`、`public_state`、`pending`、`events`、`observer_log` 和终局 `summary`。同步 `/api/smoke` 仍保留给测试和命令行烟测。

## 当前边界

已经完成：

- React + Ant Design 中文桌游房间 Web 控制台。
- 准备室/对局现场双模式前端。
- Avalon 内部脚本 AI 和真实 Codex CLI 对局。
- Texas 内部脚本 AI 和真实 Codex CLI 对局。
- AI 等级、姓名、人格、风格、戏剧性、话量和误判倾向配置。
- AI 模型、默认中等思考强度、中文人物阵容和公开设定配置。
- 异步后台启动和实时轮询状态。
- 并行 Codex CLI worker 编排。
- AI 公共发言和内部想法观战。
- 玩家 token 隔离网关。
- 会话、快照、事件、观战日志、战报落盘。
- 通用 bot/Codex runtime 与游戏模块 prompt/脚本策略解耦。

后续再做：

- AI 玩家长期记忆恢复。
- Texas 完整下注街、筹码、盲注和加注策略。
- 更完整的图形化回放播放器。
- 云端房间和远程联机。
