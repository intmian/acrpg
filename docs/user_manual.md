# ACRPG 用户说明书

ACRPG 是一个本地 Web 桌游运行器。Python 引擎负责规则、发牌、身份、合法行动校验和胜负判断；AI 玩家只通过自己的玩家视角决策。管理员和观战者可以看到战况、公共发言，以及 AI 的内部想法。

当前版本不需要桌面端程序。

## 启动 Web

```powershell
python -m acrpg serve --host 127.0.0.1 --port 8765
```

浏览器打开：

```text
http://127.0.0.1:8765
```

Web 控制台使用 React + Ant Design 构建，可以直接运行已构建的 `web/dist`。开发前端时再使用：

```powershell
npm install
npm run build
```

## Web 当前功能

- 选择游戏：Avalon 或 Texas Hold'em。
- 配置随机 seed。
- 配置玩家数：Avalon 支持 5 到 10 人；Texas Hold'em 支持 2 到 10 人。
- 为每个 AI 玩家设置 Level 1 到 Level 5。
- 一键随机生成 AI 等级。
- 选择运行模式：`Mock` 或 `Codex CLI`。
- 配置管理员模型和思考强度：例如 `gpt-5.5`、`low`、`xhigh`。
- 启动对局并展示终局战报。
- 查看战况摘要、任务/投票历史或 Texas 公共牌。
- 查看 NPC 公共发言。
- 查看 NPC 内部想法，供管理员观战和审计。

`Mock` 模式适合快速测试和回归。`Codex CLI` 会真实启动 Codex CLI 子进程，耗时明显更长。

## 命令行对局

快速 Avalon mock 对局：

```powershell
python -m acrpg smoke --game avalon --players 5 --seed 123
```

快速 Texas mock 对局：

```powershell
python -m acrpg smoke --game texas_holdem --players 4 --seed 123
```

指定 AI 等级：

```powershell
python -m acrpg smoke --game avalon --players 6 --levels 1,2,3,4,5,2 --seed 123
```

真实 Codex CLI Avalon 对局：

```powershell
python -m acrpg smoke --game avalon --players 5 --backend codex-cli --seed 124 --model gpt-5.5 --thinking low
```

真实 Codex CLI Texas 对局：

```powershell
python -m acrpg smoke --game texas_holdem --players 2 --backend codex-cli --seed 321 --model gpt-5.5 --thinking low
```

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

## 观战信息

观战面板会展示：

- 胜者和终局原因。
- 决策次数和事件数。
- Avalon 任务历史、投票历史和比分。
- Texas 公共牌和摊牌结果。
- NPC 公共发言。
- NPC 内部想法。

内部想法只写入管理员观战日志，不会进入普通玩家可见事件流。

## 玩家隔离命令

创建一局并停在初始待行动状态：

```powershell
python -m acrpg smoke --seed 123 --stop-after-start
```

查看玩家视角：

```powershell
python -m acrpg player view --token <token>
```

查看玩家可见事件：

```powershell
python -m acrpg player events --token <token> --since 0
```

查看合法行动：

```powershell
python -m acrpg player legal-actions --token <token> --request-id <request_id>
```

提交决策：

```powershell
python -m acrpg player submit --token <token> --request-id <request_id> --response-file response.json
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

## 当前边界

已经完成：

- React + Ant Design Web 控制台。
- Avalon mock 和真实 Codex CLI 对局。
- Texas mock 和真实 Codex CLI 对局。
- AI 等级配置和随机等级。
- 管理员模型和思考强度配置。
- 并行 Codex CLI worker 编排。
- NPC 公共发言和内部想法观战。
- 玩家 token 隔离网关。
- 会话、快照、事件、观战日志、战报落盘。

后续再做：

- AI 玩家长期记忆恢复。
- Texas 完整下注街、筹码、盲注和加注策略。
- 更完整的图形化回放播放器。
- 云端房间和远程联机。
