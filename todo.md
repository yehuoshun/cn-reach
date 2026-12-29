# 交接 TODO · 小黑盒适配器（feat/heybox-adapter）

> 更新时间：2026-12-28
> 工作分支：`feat/heybox-adapter`（已推送到 `origin/feat/heybox-adapter` @ e340006，基线 `origin/main` @16c29bc）
> 目标：在 `cn-reach` 里加入**小黑盒（HeyBox）匿名只读**适配器。
> 本文件位于 `main` 仓库根目录；分支 `feat/heybox-adapter` 里也有一份（合并时若报 `todo.md` add/add 冲突，保留 `main` 这份并在完工后按规则处理）。

## 怎么续做

```bash
git fetch origin
# 在独立 worktree 里续做（不要在主检出直接改）
git worktree add tmp/<任务id>/wt origin/feat/heybox-adapter
```

> 上一轮的临时探测目录（`tmp/cn-reach-heybox-probe/`，含 probe 脚本与 worktree）已清理；代码都在远端分支里。

## 已完成（commit e340006）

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
- **已冒烟**：`get_adapter("heybox").doctor()` 返回 ok；`heybox.call("suggest", keyword="黑神话")` 返回正常；20 项能力清单可列出。
- **隐私扫描**：本轮暂存文件 `gitleaks dir` 零命中。

## 未完成（下一步按顺序做）

1. **统一入口**（多平台）
   - 新增统一 CLI（建议 `adapters/cli.py`）：`cn-reach <platform> <capability> [args]`、`cn-reach list [platform]`、`cn-reach doctor [platform]`，并保留 `cn-reach <capability>` 默认走 bilibili 的旧写法。
   - 统一 MCP：工具名需要带平台前缀避免重名（如 `bilibili_search` / `heybox_search`），或另定方案；同步更新 `mcp.py`、测试与文档。
   - `pyproject.toml` 的两个入口脚本、`cli_entry.py` / `mcp_entry.py` 改指向统一入口。
2. **测试**
   - 新增 `tests/test_heybox_*.py`：签名向量、client 错误归一化、能力 handler（mock 网络）、契约测试（无 URL 泄漏、bind 校验）、MCP。
   - 更新受影响的旧测试：`test_skill_package.py`（29→49 项）、`test_bili_mcp.py`（工具数量/命名）、`test_bili_contract.py`（如入口变化）。
3. **工作流**
   - `.github/workflows/build-cli.yml` / `build-mcp.yml` 断言的 `29` 改为实际能力总数（49）；确认 `cli_entry.py` / `mcp_entry.py` 仍可打包。
4. **文档**
   - README：平台矩阵把小黑盒从 🗺️ 规划 改为 ✅ 可用，写明 20 项能力与"匿名只读"；能力清单补小黑盒一节；CLI/MCP 用法更新平台参数；结构树补 `adapters/heybox/`；测试数量更新。
   - `skills/cn-reach/SKILL.md` 与 `references/capabilities.md`：补小黑盒能力、触发说明，数量更新（测试里有 `29 项` 与 `| \`name\` |` 行数断言）。
   - `CHANGELOG.md`：新增一节（版本号 `pyproject.toml` 与 MCP `SERVER_VERSION` 一起升到 0.2.0）。
   - `docs/adding-a-platform.md` 可补充多平台入口约定。
5. **验证**：`python -m unittest discover -s tests -t . -v` 全绿；再做一次真实接口冒烟（注意频率，别触发 show_captcha）。
6. **提交推送**：分支上 commit + push；验收全过后合 `main`、推送、删远端/本地分支与 worktree。

## 关键约定与坑

- 小黑盒匿名接口对频率很敏感，连续快发会返回 `status=show_captcha`；`client.MIN_INTERVAL = 0.8` 秒，探测时不要并发刷。
- `link/tree`（帖子详情）、`author_info`、`following/list`、`steam/screenshot` 匿名被拦（show_captcha / 需登录），所以**没有**做帖子详情能力。
- 对外只暴露**能力**、不暴露端点：`catalog()` 不能出现 URL / 接口路径；测试里有 banned token 断言。
- 项目零第三方依赖，只允许标准库；时间统一按北京时间渲染。
- 工作区根 `config/heybox.json` 里有凭据字段，**不要读取/回显/入库**；本适配器不使用任何凭据。
- 20 项能力清单：`banner` `feed` `game` `game_infos` `game_intro` `game_posts` `hot_games` `hot_search` `match_games` `match_leagues` `match_list` `related` `search` `suggest` `topic_categories` `topic_feeds` `topic_menu` `user` `user_posts` `wiki_search`。
