# ACRPG 用户说明书

ACRPG 是一个本地 Web 桌游运行器。游戏规则、身份分配、行动校验和胜负判断由 Python 引擎确定性执行；AI 或人类玩家只通过自己的玩家视角做决策。

当前版本聚焦 Web 使用，不需要桌面端程序。

## 当前可用功能

### Web 控制台

启动：

```powershell
python -m acrpg serve --host 127.0.0.1 --port 8765
```

打开：

```text
http://127.0.0.1:8765
```

Web 页面当前可以：

- 配置随机 seed。
- 配置阿瓦隆玩家数量，支持 5 到 10 人。
- 为每个 AI 玩家选择 Level 1 到 Level 5。
- 一键随机生成 AI 等级。
- 配置管理员 AI 参数：Codex 模型和思考强度。
- 启动一局阿瓦隆 mock AI 对局。
- 查看战况摘要，包括胜负原因、比分、任务历史和投票历史。
- 查看 NPC 的公共发言。
- 查看 NPC 的内部想法，供管理员和观战视角审计。

### 阿瓦隆确定性引擎

当前已实现的游戏是阿瓦隆。

支持：

- 5 到 10 名玩家。
- 自动分配角色、阵营、队长和任务人数。
- 组队、讨论、投票、任务牌、刺杀梅林。
- 合法行动校验。
- 自动计算任务结果、比分和胜负。
- 每个玩家独立私有观察，包括角色、阵营和夜晚信息。

### Mock AI 对局

命令行可以直接运行一局 mock AI 对局：

```powershell
python -m acrpg smoke --seed 123
```

可配置玩家数量和等级：

```powershell
python -m acrpg smoke --seed 123 --players 6 --levels 1,2,3,4,5,2
```

可配置管理员 AI 参数：

```powershell
python -m acrpg smoke --seed 123 --model gpt-5.5 --thinking xhigh
```

输出包含：

- `session_id`：会话 ID。
- `players`：玩家配置和 AI 等级。
- `config.admin_ai`：管理员配置的模型和思考强度。
- `winner`：胜利阵营。
- `result`：最终战报。
- `observer_log`：NPC 公共发言和内部想法。
- `decision_count`：玩家决策次数。
- `event_count`：引擎事件数量。

### 观战信息

当前观战不是复杂的图形化回放播放器，而是面向管理员的战况面板。

可以看到：

- 最终比分。
- 每轮任务队伍和成败。
- 每轮投票结果。
- NPC 公共发言。
- NPC 内部想法。

内部想法不会进入玩家可见事件流。玩家通过 token 查询事件时，只能看到引擎事件，不会看到其他 NPC 的内心想法。

### 玩家隔离网关

外部 AI 或人工控制器通过玩家 token 参与游戏，不能直接读取全局 session 文件。

创建一局停在初始待行动状态的游戏：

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

其中：

- `decision` 是提交给引擎的真实行动。
- `message` 是公共发言。
- `thoughts` 是管理员观战可见的内部想法，不返回给其他玩家。

### Codex CLI 配置边界

管理员在 Web 或 CLI 中配置的模型和思考强度会进入 Codex CLI worker 边界。

当前命令构建规则：

```text
codex --model <model> -c model_reasoning_effort="<thinking>"
```

例如：

```text
codex --model gpt-5.5 -c model_reasoning_effort="xhigh"
```

Codex CLI worker 也会在初始化 prompt 中写入模型和思考强度，确保 AI 玩家知道本局管理员配置。

当前真实 Codex 子进程的自动托管启动仍保留为受控边界，因为需要稳定的机器交互协议。配置链路已经打通，后续打开自动启动时会复用同一套参数。

## 阿瓦隆行动格式

组队：

```json
{"action": "nominate_team", "team": ["P1", "P2"]}
```

讨论：

```json
{"action": "speak"}
```

跳过讨论：

```json
{"action": "pass"}
```

投赞成票：

```json
{"action": "approve"}
```

投反对票：

```json
{"action": "reject"}
```

任务成功：

```json
{"action": "success"}
```

任务失败：

```json
{"action": "fail"}
```

刺杀梅林：

```json
{"action": "assassinate", "target": "P5"}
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
| `events.jsonl` | 玩家可见的引擎事件流 |
| `observer_log.jsonl` | 管理员观战日志，包含公共发言和内部想法 |
| `summary.json` | 终局战报 |
| `replay.json` | 战报、事件流和观战日志 |

## 当前边界

已经完成：

- Web 控制台。
- 阿瓦隆 mock AI 对局。
- 前端配置 AI 等级和随机等级。
- 管理员配置 Codex 模型和思考强度。
- 战况查看。
- NPC 公共发言查看。
- NPC 内部想法查看。
- 玩家 token 隔离网关。
- 会话、快照、事件、观战日志、战报落盘。

后续再做：

- 真实 Codex CLI 玩家自动启动和托管。
- AI 玩家长期记忆恢复。
- 德州扑克可运行引擎。
- 云端房间和远程联机。

桌面端不作为目标。

