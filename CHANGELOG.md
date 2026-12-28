# 更新日志 / Changelog

格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)；节标题与 GitHub Release tag 一致（如 `## v0.1.0`），发版时取当前 tag 的整节作为 Release 正文。

## v0.1.1 — 2026-12-28

### 新增 / Added

- **Agent Skill 版**：新增 `skills/cn-reach/SKILL.md` 与 `references/capabilities.md`，把 29 项 B站公开只读能力、常用命令和边界说明做成可安装的 Agent Skill；Release 附带 `cn-reach-skill.zip` 与同名 `.zip.sha256`。

### 修复 / Fixes

- `cn-reach-skill.zip` 去掉多余的 `cn-reach/` 顶层目录：解压后直接是 `SKILL.md` 与 `references/capabilities.md`。

### 工程 / Engineering

- 发版：`.github/workflows/build-skill.yml` 打出 `cn-reach-skill.zip`，与 CLI、MCP 的 6 个 zip 一起发到同一个 `cn-reach v0.1.1` GitHub Release。
- 版本号：`pyproject.toml` 与 MCP `serverInfo.version` 升到 0.1.1。

## v0.1.0 — 2026-12-28

### 新增 / Added

- **29 项 B站公开只读能力**：搜索、视频详情、字幕、评论与回复、UP 主、排行榜、番剧、合集、动态等，仅使用公开数据，不需要登录态。
- **CLI**：`cn-reach` 命令行，`list` 列出全部能力，`search` / `video` 等子命令直接调用。
- **MCP stdio server**：`cn-reach-mcp`，把 29 项能力暴露为 29 个只读 MCP 工具（JSON-RPC 2.0 over stdio）。
- **三平台单文件包**：Linux / macOS / Windows 的 CLI 与 MCP 共 6 个 zip，每个 zip 附同名 `.zip.sha256`。

### 工程 / Engineering

- CI：Linux / Windows / macOS × Python 3.10 / 3.12 离线单测，另有人工触发的 live-smoke。
- 发版：推 `v*` tag 触发 `.github/workflows/release.yml`，把 CLI 与 MCP 的 6 个 zip 发到同一个 `cn-reach vX.Y.Z` GitHub Release；Release 正文即本文件对应版本一节。
- 文档：`README.md` 与 `DISCLAIMER.md` 说明只读边界与不做清单。
