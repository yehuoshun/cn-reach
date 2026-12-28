---
name: cn-reach
description: 中国平台只读能力路由器：B站 29 项公开只读能力（搜索、视频详情、字幕、评论、UP主、榜单、番剧、动态、合集等）。当用户要查 B站 / Bilibili 的视频、字幕、评论、UP 主、榜单等内容时使用。
---

# cn-reach

把 B站 29 项公开只读能力统一成一个 CLI / MCP stdio server。零第三方依赖，Python ≥ 3.10。

先把 `cn-reach` 放进 PATH（或在本仓库内用 `python -m adapters.bilibili.cli`）。
同版本 Release 里有 CLI 的 `cn-reach-<os>-<arch>.zip` 单文件包，解压即用。

## 触发场景

- 搜索 B站视频 / 用户 / 直播 / 专栏 / 番剧，看搜索联想、热搜
- 看视频详情、分P、字幕、评论、楼中楼、相关推荐、标签
- 看 UP 主信息、投稿、动态、专栏、公开收藏夹
- 看排行榜、综合热门、首页推荐、番剧时间表与排行、合集、公开笔记

## 先跑这两条

```bash
cn-reach list    # 29 项能力：名字 / 说明 / 参数（JSON；参数以此为准，不要凭记忆猜）
cn-reach doctor  # cookie / 登录态 / wbi 体检；退出码 3 = 体检不通过
```

- 所有输出是 JSON（stdout）；错误走 stderr（`[api|risk|network|auth|not_found] ...`，退出码 2）。
- 必填参数当位置参数传，其余用 `--名字 值`（`page_size` → `--page-size`）。
- 有 cookie 更稳：`CNREACH_BILI_COOKIE` / `BILI_COOKIE_FILE`，或 `config/bilibili_cookies.txt`。
  `up_info` / `up_videos` 匿名请求可能被 B站风控。

## 常用示例

```bash
cn-reach search "关键词" --limit 5
cn-reach video BV1tXx56WECd
cn-reach subtitle BV1bU4y1s7Cr --max-chars 3000
cn-reach comments BV1tXx56WECd --limit 20 --sort hot
cn-reach ranking --rid 0 --limit 50
```

## 能力速查（29 项，全部公开、只读）

- **内容取数（15）**：search, video, pages, subtitle, comments, replies, related, hot_search, suggest, tags, collections, collection_items, notes, note, note_forbid
- **站点结构（14）**：ranking, popular, up_info, up_videos, season, dynamic, bangumi_timeline, bangumi_rank, user_articles, user_fav_folders, live_rooms, article_rank, popular_series, home_feed

完整参数表见 `references/capabilities.md`，或直接 `cn-reach list`。
MCP 客户端：同 Release 的 `cn-reach-mcp-<os>-<arch>.zip` 是等价的 MCP stdio server（29 个只读工具，工具名与能力名一致）。

## 边界

- **只读**：不发评论、不点赞、不投币、不收藏、不私信，不提供任何写操作。
- 不下载音视频、不碰付费/会员内容、不绕验证码与风控、不做批量采集。
- 合理控制调用频率；Cookie 只从环境变量或本地文件读，**绝不打印、不写进回复**。
- 使用前读 `DISCLAIMER.md`：非官方个人项目，与哔哩哔哩无关联。
