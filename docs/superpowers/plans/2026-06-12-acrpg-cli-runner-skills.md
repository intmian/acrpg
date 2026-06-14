# ACRPG CLI Runner Skills Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement the ACRPG CLI/runner/skills refactor with deterministic script-bot validation and a Codex Admin-side subagent adapter.

**Architecture:** Add an `acrpg` Python package for CLI and Admin-side runner. Keep `engine` and `engine/games` authoritative and rule-only. Add project-local skills that guide Admin and Bot agents without embedding runtime behavior in engine/bridge. Real Codex subagents are connected through an Admin-side file adapter because normal Python code cannot call Codex conversation tools directly.

**Tech Stack:** Python standard library, `unittest`, existing `engine.games` modules and JSON-compatible session artifacts.

---

## Tasks

- [x] Add `acrpg` package with CLI, session utilities, game registry, script-bot backend, and runner.
- [x] Add tests for config generation, runner summary/replay, and response validation.
- [x] Fix bridge `game_over` terminal cleanup.
- [x] Update `AGENTS.md` Windows docs to avoid `utf8NoBOM`.
- [x] Add `skills/acrpg-admin/SKILL.md` and `skills/acrpg-bot-player/SKILL.md`.
- [x] Add `acrpg.subagents` with bot initialization prompt generation and Codex file adapter.
- [x] Add runner backend initialization and retry flow for invalid JSON shape or engine-rejected decisions.
- [x] Add `python -m acrpg run --backend codex-file`.
- [x] Add `python -m acrpg submit-subagent-response`.
- [x] Add `python -m acrpg pending` to list unanswered Codex subagent requests.
- [x] Add `python -m acrpg summarize` for readable session reports.
- [x] Add `python -m acrpg game-info` and `acrpg/game_mods.py` for game mod metadata.
- [x] Add `pyproject.toml` with the `acrpg` console script.
- [x] Add bridge recovery-chain test coverage for restart + pending observation export.
- [x] Run `python -m unittest discover -v`, `python -m compileall engine tests acrpg`, and an Avalon six-AI CLI smoke test.
