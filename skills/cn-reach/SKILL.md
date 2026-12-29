---
name: cn-reach
description: 中国平台只读能力路由器：B站 29 项（搜索、视频详情、字幕、评论、UP主、榜单、番剧、动态等）+ 小黑盒 20 项（游戏详情、评分、社区帖子、搜索、赛事等）公开只读能力。当用户要查 B站 / Bilibili 或 小黑盒 / HeyBox 的视频、游戏、社区、赛事等内容时使用。
---

# cn-reach

把 B站 29 项 + 小黑盒 20 项 = 49 项公开只读能力统一成一个 CLI / MCP stdio server。零第三方依赖，Python ≥ 3.10。

先把 `cn-reach` 放进 PATH（或在本仓库内用 `python -m adapters.cli`）。
同版本 Release 里有 CLI 的 `cn-reach-<os>-<arch>.zip` 单文件包，解压即用。

## 触发场景

- B站：搜索视频 / 用户 / 直播 / 专栏 / 番剧，看视频详情、分P、字幕、评论、楼中楼、相关推荐、标签、UP 主、动态、排行榜、热门、首页推荐、番剧时间表与排行、合集、公开笔记
- 小黑盒：搜帖子 / 游戏、看联想与热搜、首页推荐流、社区板块与板块流、相关推荐、攻略站 Wiki、热门游戏榜、游戏详情 / 评分 / 评价统计 / 简介 / 盒友评价、用户主页与投稿、赛事游戏 / 联赛 / 赛程

## 先跑这两条

```bash
cn-reach platforms  # 有哪些平台、各有多少能力
cn-reach list       # 49 项能力：名字 / platform / 说明 / 参数（JSON；参数以此为准）
cn-reach doctor     # 体检所有平台（bilibili cookie/登录态/wbi，heybox 匿名链路）；退出码 3 = 有平台不通过
```

- 所有输出是 JSON（stdout）；错误走 stderr（`[api|risk|network|auth|not_found] ...`，退出码 2）。
- 调用写法：`cn-reach <platform> <能力名> [位置参数] [--参数 值]`；不写平台时旧写法默认 bilibili（`cn-reach search "关键词"`）。
- 必填参数当位置参数传，其余用 `--名字 值`（`page_size` → `--page-size`）。
- B站有 cookie 更稳：`CNREACH_BILI_COOKIE` / `BILI_COOKIE_FILE`，或 `config/bilibili_cookies.txt`；`up_info` / `up_videos` 匿名请求可能被风控。
- 小黑盒匿名只读，不需要任何 cookie/token；接口对频率敏感（内置 0.8s 节流），连续快发会触发验证码风控，别并发刷。

## 常用示例

```bash
cn-reach bilibili search "关键词" --limit 5
cn-reach bilibili video BV1tXx56WECd
cn-reach bilibili subtitle BV1bU4y1s7Cr --max-chars 3000
cn-reach bilibili comments BV1tXx56WECd --limit 20 --sort hot
cn-reach bilibili ranking --rid 0 --limit 50

cn-reach heybox search "黑神话" --search-type link
cn-reach heybox hot_games --limit 10
cn-reach heybox game 2358720
cn-reach heybox game_posts 2358720 --limit 10
cn-reach heybox feed --limit 10
cn-reach heybox topic_categories
cn-reach heybox match_games
```

## 能力速查（49 项，全部公开、只读）

- **B站 · 内容取数（15）**：search, video, pages, subtitle, comments, replies, related, hot_search, suggest, tags, collections, collection_items, notes, note, note_forbid
- **B站 · 站点结构（14）**：ranking, popular, up_info, up_videos, season, dynamic, bangumi_timeline, bangumi_rank, user_articles, user_fav_folders, live_rooms, article_rank, popular_series, home_feed
- **小黑盒 · 内容与社区（10）**：search, suggest, hot_search, feed, banner, topic_categories, topic_menu, topic_feeds, related, wiki_search
- **小黑盒 · 游戏（5）**：hot_games, game, game_infos, game_intro, game_posts
- **小黑盒 · 用户（2）**：user, user_posts
- **小黑盒 · 赛事（3）**：match_games, match_leagues, match_list

同名能力在不同平台下是分开的（`bilibili_search` vs `heybox_search`；CLI 用平台子命令区分）。
完整参数表见 `references/capabilities.md`，或直接 `cn-reach list`。
MCP 客户端：同 Release 的 `cn-reach-mcp-<os>-<arch>.zip` 是等价的多平台 MCP stdio server（49 个只读工具，工具名带平台前缀：`bilibili_*` / `heybox_*`）。

## 边界

- **只读**：不发评论、不点赞、不投币、不收藏、不私信，不提供任何写操作。
- 不下载音视频、不碰付费/会员内容、不绕验证码与风控、不做批量采集。
- 小黑盒未提供帖子详情能力（匿名访问被风控 / 需登录），只有首页流、搜索结果、板块流、相关推荐里的帖子摘要。
- 合理控制调用频率；Cookie 只从环境变量或本地文件读，**绝不打印、不写进回复**。
- 使用前读 `DISCLAIMER.md`：非官方个人项目，与哔哩哔哩、小黑盒均无关联。
