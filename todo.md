# 交接 TODO · 小黑盒适配器（feat/heybox-adapter）

> 更新时间：2027-01-01 · 状态：**已完成，已合入 main**（工作分支已删除）
> 工作分支：`feat/heybox-adapter`（已合入 main，提交见 `b7d22ae` 等）
> 目标：在 `cn-reach` 里加入**小黑盒（HeyBox）匿名只读**适配器。

## 已完成

- **接口调研**：对照 `code/heybox-api/` 与实测，筛出 20 个匿名可访问的公开只读接口，不需要 cookie / pkey / tokenid / `_rnd` v16（AES 依赖因此不需要，保持零第三方依赖）。
- **能力实现**（`adapters/heybox/`，共 20 项，全部 `auth=False`、只读）：
  - 内容社区 10 项：`search` `suggest` `hot_search` `feed` `banner` `topic_categories` `topic_menu` `topic_feeds` `related` `wiki_search`
  - 游戏 5 项：`hot_games` `game` `game_infos` `game_intro` `game_posts`
  - 用户 2 项：`user` `user_posts`
  - 赛事 3 项：`match_games` `match_leagues` `match_list`
- **基础设施**：
  - `adapters/heybox/signing.py`：纯标准库 hkey 签名（算法从 `heybox-api` 的 hkey 部分移植），确定性向量已核对。
  - `adapters/heybox/client.py`：匿名请求层（公共参数、节流 0.8s、网络/5xx 重试、429 退避、`status` 归一化、`show_captcha` / `login` 报错）。
  - `adapters/heybox/normalize.py`：帖子 / 游戏 / 用户 / 话题 / 时间归一化。
  - 能力注册表 `adapters/heybox/capabilities/`（`spec.py`、`_shared.py`、`content.py`、`games.py`、`users.py`、`matches.py`、`__init__.py`）。
  - `adapters/__init__.py` 已登记 `heybox`（`get_adapter("heybox")` 可用）。
- **统一入口（多平台）**：
  - `adapters/cli.py`：`cn-reach platforms`、`cn-reach list [platform]`、`cn-reach doctor [platform]`、`cn-reach <platform> <capability>`；旧写法不写平台默认 bilibili。`adapters.bilibili.cli` 保留。
  - `adapters/mcp.py`：49 个只读工具（`bilibili_*` / `heybox_*`），`adapters.bilibili.mcp` 为兼容转发。
  - `pyproject.toml`、`cli_entry.py`、`mcp_entry.py` 指向统一入口；版本 0.2.0。
- **测试**：新增小黑盒单元 / 契约 / 内容 / 联网测试与统一 CLI / MCP 测试；旧测试同步（Skill 29→49、MCP 命名）。离线 280 条全绿（skipped 38），`CNREACH_LIVE=1` 小黑盒 5 条冒烟通过，20 项能力均经真实接口冒烟验证。
- **工作流**：`build-cli.yml` / `build-mcp.yml` 能力数断言 29 → 49。
- **文档**：README / SKILL.md / references/capabilities.md / CHANGELOG.md（v0.2.0）/ docs/adding-a-platform.md 均已更新。
- **隐私扫描**：变更文件 `gitleaks dir` 零命中。

## 关键约定与坑

- 小黑盒匿名接口对频率很敏感，连续快发会返回 `status=show_captcha`；`client.MIN_INTERVAL = 0.8` 秒，探测时不要并发刷。
- `link/tree`（帖子详情）、`author_info`、`following/list`、`steam/screenshot` 匿名被拦（show_captcha / 需登录），所以**没有**做帖子详情能力。
- 对外只暴露**能力**、不暴露端点：`catalog()` 不能出现 URL / 接口路径；测试里有 banned token 断言。
- 项目零第三方依赖，只允许标准库；时间统一按北京时间渲染。
- 工作区根 `config/heybox.json` 里有凭据字段，**不要读取/回显/入库**；本适配器不使用任何凭据。
- 20 项能力清单：`banner` `feed` `game` `game_infos` `game_intro` `game_posts` `hot_games` `hot_search` `match_games` `match_leagues` `match_list` `related` `search` `suggest` `topic_categories` `topic_feeds` `topic_menu` `user` `user_posts` `wiki_search`。
