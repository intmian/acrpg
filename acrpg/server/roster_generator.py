from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import uuid
from typing import Any


POKER_STYLES = {"TAG", "LAG", "Rock", "Maniac", "Calling Station"}


def generate_roster_with_codex(
    session_root: Path,
    game: str,
    player_count: int,
    model: str | None = None,
    thinking: str | None = None,
) -> dict[str, Any]:
    workspace = Path(session_root) / ".roster-generator" / uuid.uuid4().hex[:12]
    workspace.mkdir(parents=True, exist_ok=True)
    schema_file = workspace / "roster.schema.json"
    output_file = workspace / "roster.json"
    schema_file.write_text(json.dumps(_schema(), ensure_ascii=False, indent=2), encoding="utf-8")

    command = [_codex_command(), "exec"]
    if model:
        command.extend(["--model", model])
    if thinking:
        command.extend(["-c", f'model_reasoning_effort="{thinking}"'])
    command.extend(
        [
            "--skip-git-repo-check",
            "--sandbox",
            "read-only",
            "--output-schema",
            str(schema_file),
            "--output-last-message",
            str(output_file),
            "-",
        ]
    )

    result = subprocess.run(
        command,
        cwd=workspace,
        input=_prompt(game, player_count),
        text=True,
        check=False,
        capture_output=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"codex roster generation failed: {_safe_process_error(result.stderr, result.stdout)}")
    if not output_file.exists():
        raise RuntimeError("codex roster generation did not write a response file")
    return _normalize_payload(json.loads(_strip_fences(output_file.read_text(encoding="utf-8"))), player_count)


def _prompt(game: str, player_count: int) -> str:
    module_label = "德州扑克" if game == "texas_holdem" else "阿瓦隆"
    return f"""为本地 AI 桌游生成一个中文人物阵容 JSON。

游戏：{module_label}
人数：{player_count}

硬性要求：
- 只生成“人物阵容/人物谱”，不要生成带剧情事件的主题，不要写“夜议、危机、刺杀案、战争前夜、取经途中”这类已经发生的场景。
- 如果使用架空设定，setting 必须补全世界观：权力结构、公开阵营/机构、角色之间的社会位置。不要写“北境领袖”这种读者无法理解的空泛称呼。
- 可以使用历史、神话、现实公共人物或完全架空人物。现实人物只能使用公开形象和沟通风格，不要编造私密动机或现实指控。
- 玩家名必须是桌面名，不能叫 P1、P2、玩家1、Bot1。
- 角色 persona 必须能直接指导 bot 说话风格和判断偏好。
- strategy、chaos、talkativeness、fallibility 都是 1 到 5 的整数。
- chaos 4-5 最多 1 人；chaos 3 及以上最多 2 人。
- 如果是德州扑克，每个 profile 的 pokerStyle 必须是 TAG、LAG、Rock、Maniac、Calling Station 之一。

返回 JSON，不要 markdown。字段：
{{
  "storyTheme": "阵容名称",
  "tone": "整体说话气质",
  "setting": "完整但不带具体剧情的设定说明",
  "profiles": [
    {{
      "name": "桌面名",
      "style": "短风格标签",
      "persona": "人格、判断偏好、说话方式",
      "strategy": 1,
      "chaos": 1,
      "talkativeness": 1,
      "fallibility": 1,
      "pokerStyle": "TAG"
    }}
  ]
}}
"""


def _schema() -> dict[str, Any]:
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["storyTheme", "tone", "setting", "profiles"],
        "properties": {
            "storyTheme": {"type": "string"},
            "tone": {"type": "string"},
            "setting": {"type": "string"},
            "profiles": {
                "type": "array",
                "minItems": 2,
                "maxItems": 10,
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": [
                        "name",
                        "style",
                        "persona",
                        "strategy",
                        "chaos",
                        "talkativeness",
                        "fallibility",
                        "pokerStyle",
                    ],
                    "properties": {
                        "name": {"type": "string"},
                        "style": {"type": "string"},
                        "persona": {"type": "string"},
                        "strategy": {"type": "integer", "minimum": 1, "maximum": 5},
                        "chaos": {"type": "integer", "minimum": 1, "maximum": 5},
                        "talkativeness": {"type": "integer", "minimum": 1, "maximum": 5},
                        "fallibility": {"type": "integer", "minimum": 1, "maximum": 5},
                        "pokerStyle": {"type": "string", "enum": sorted(POKER_STYLES)},
                    },
                },
            },
        },
    }


def _normalize_payload(payload: dict[str, Any], player_count: int) -> dict[str, Any]:
    profiles = list(payload.get("profiles") or [])
    if len(profiles) != player_count:
        raise ValueError(f"generated profile count must be {player_count}, got {len(profiles)}")
    normalized = {
        "storyTheme": _clean_text(payload.get("storyTheme"), "Codex 生成阵容"),
        "tone": _clean_text(payload.get("tone"), "自然、有辨识度、适合桌面博弈"),
        "setting": _clean_text(payload.get("setting"), "由 Codex 生成的人物阵容。"),
        "playerCount": player_count,
        "profiles": [],
    }
    chaos_values: list[int] = []
    for index, profile in enumerate(profiles):
        chaos = _clamp_scale(profile.get("chaos"), 1)
        chaos_values.append(chaos)
        normalized["profiles"].append(
            {
                "name": _clean_text(profile.get("name"), f"席位 {index + 1}"),
                "style": _clean_text(profile.get("style"), "自然"),
                "persona": _clean_text(profile.get("persona"), "有明确桌面风格的 AI 玩家"),
                "strategy": _clamp_scale(profile.get("strategy"), 3),
                "chaos": chaos,
                "talkativeness": _clamp_scale(profile.get("talkativeness"), 3),
                "fallibility": _clamp_scale(profile.get("fallibility"), 2),
                "pokerStyle": profile.get("pokerStyle") if profile.get("pokerStyle") in POKER_STYLES else "TAG",
            }
        )
    if sum(1 for value in chaos_values if value >= 4) > 1 or sum(1 for value in chaos_values if value >= 3) > 2:
        raise ValueError("generated chaos distribution violates table limits")
    return normalized


def _clean_text(value: Any, default: str) -> str:
    text = str(value or "").strip()
    return text or default


def _clamp_scale(value: Any, default: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        number = default
    return max(1, min(5, number))


def _strip_fences(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        lines = [line for line in text.splitlines() if not line.strip().startswith("```")]
        text = "\n".join(lines).strip()
    return text


def _codex_command() -> str:
    executable = shutil.which("codex.cmd") or shutil.which("codex.exe") or shutil.which("codex")
    if executable is None:
        raise RuntimeError("Codex executable not found; install Codex CLI to generate a roster")
    return executable


def _safe_process_error(stderr: str, stdout: str) -> str:
    lines = [line.strip() for line in (stderr + "\n" + stdout).splitlines() if line.strip()]
    error_lines = [line for line in lines if line.startswith("ERROR:")]
    if error_lines:
        return " ".join(error_lines[-3:])
    return "Codex CLI returned no structured response; see server logs for details."
