# cn-reach 🇨🇳

> **让 AI Agent 真正用上中国平台。**
> B站、小黑盒、微博、知乎、贴吧、抖音、小红书…… 一个统一的多后端接入层。

`cn-reach` 是给 AI Agent（OpenClaw / Claude / Cursor / 任意 MCP 客户端）用的「中国平台能力路由器」：
把每个平台的**只读能力**（搜索、详情、榜单、字幕、评论）收敛成一套一致的调用方式，
Agent 不用关心背后是官方 API、第三方 CLI、浏览器登录态还是 MCP server。

> 🌍 兄弟项目：海外平台交给 [Agent-Reach](https://github.com/Panniantong/Agent-Reach)；
> `cn-reach` 专注**国内平台**——尤其那些没有公开 API、或 API 门槛高的服务。

---

## 为什么做这个

- 海外有 Composio / Nango 这类「一个平台连上千个 App」的聚合层，**国内没有对应的开源实现**。
- 国内平台各自为政：官方 API 要么没有、要么要企业资质；能用的多是社区 CLI / 浏览器自动化，散落各处。
- Agent 想要「看一眼小黑盒上这个游戏的风评」「翻一下 B站这条视频的评论区」，现在得逐个人肉拼装。

`cn-reach` 想做的事很简单：**给 Agent 一双手，能伸进国内平台拿信息。**

---

## 平台矩阵

状态口径：`✅ 可用` = 已能稳定调用 · `🧪 预研` = 有可行路径待验证 · `🗺️ 规划` = 只有接口设想 · `🙋 招募` = 欢迎 PR

| 平台 | 能力 | 后端 | 状态 |
|---|---|---|---|
| **B站 / Bilibili** | 搜索、详情、字幕、评论、榜单、UP主、番剧、动态、热搜、合集、公开笔记、番剧时间表与排行、首页推荐等 **29 项能力**（全部公开） | 官方 web API（wbi 签名 + Cookie） | ✅ 可用 |
| **小黑盒 / HeyBox** | 游戏详情、评分、资讯、社区帖子 | 登录态 API（逆向） | 🗺️ 规划 |
| 微博 / Weibo | 搜索、热搜、用户时间线 | web API + Cookie | 🗺️ 规划 |
| 知乎 / Zhihu | 搜索、问答、专栏 | web API + Cookie | 🗺️ 规划 |
| 百度贴吧 / Tieba | 吧内帖子、搜索 | web API | 🗺️ 规划 |
| 抖音 / Douyin | 用户、视频、搜索 | 登录态 / 第三方 | 🗺️ 规划 |
| 豆瓣 / Douban | 条目、评分、短评 | 公开 API | 🗺️ 规划 |
| 小红书 / Xiaohongshu | 搜索、笔记 | 登录态 MCP | 🤝 见 awesome-china-mcp |
| NGA / 虎扑 | 板块、帖子 | web API | 🙋 招募 |

> 只读优先。写操作（发帖、评论、点赞）默认不提供；确需时走显式、可审计的开关。
>
> 使用前请先读 [`DISCLAIMER.md`](DISCLAIMER.md)：本项目只做只读查阅，明确不支持下载音视频、会员内容、绕过风控与批量采集。

---

## 获取 CLI

GitHub Actions（`.github/workflows/build-cli.yml`）用 PyInstaller 打三平台单文件 CLI：
push `main` / PR / 手动触发的产物在该次 run 的 **Artifacts** 里
（`cn-reach-linux-x86_64.zip` / `cn-reach-windows-x86_64.zip` / `cn-reach-macos-x86_64.zip`，旁边带同名 `.sha256`），
推 `v*` tag 会触发 `.github/workflows/release.yml`，把 CLI 和 MCP 的 6 个 zip 与 Skill 包发到同一个 `cn-reach vX.Y.Z` GitHub Release（changelog 见 [CHANGELOG.md](CHANGELOG.md)）。解压后得到 `cn-reach`（Windows 为 `cn-reach.exe`），下载即用，不需要 Python：

```bash
./cn-reach list
./cn-reach search "关键词" --limit 5
```

本地也可 `pip install .` 后直接用 `cn-reach` 命令（Python ≥ 3.10，零第三方依赖）。
打包版凭据优先看 `CNREACH_BILI_COOKIE` / `BILI_COOKIE_FILE` 环境变量，其次看 exe 同目录的 `config/bilibili_cookies.txt`。

### MCP 版（stdio）

同一套 29 个能力也提供 MCP stdio server（一个能力 = 一个 MCP 只读工具，工具名与参数和 CLI 一致）。
GitHub Actions（`.github/workflows/build-mcp.yml`）打出三平台 zip 包
`cn-reach-mcp-linux-x86_64.zip` / `cn-reach-mcp-windows-x86_64.zip` / `cn-reach-mcp-macos-x86_64.zip`（旁边带同名 `.sha256`）；
与 CLI 同版本发布：`release.yml` 会把它一起发到同一个 `cn-reach vX.Y.Z` GitHub Release。解压后得到 `cn-reach-mcp`（Windows 为 `cn-reach-mcp.exe`）。本地 `pip install .` 后有 `cn-reach-mcp` 命令，
也可 `python -m adapters.bilibili.mcp`。

MCP 客户端配置（`command` 指向下载的可执行文件即可，不需要 `args`）：

```json
{
  "mcpServers": {
    "cn-reach": { "command": "C:/path/to/cn-reach-mcp.exe" }
  }
}
```

握手走 JSON-RPC 2.0 over stdio（newline-delimited），`tools/list` 列出 29 个工具，`tools/call` 返回 JSON 文本。

### Skill 版（Agent Skills）

`skills/cn-reach/SKILL.md` 是给支持 Agent Skills 的客户端用的 Skill 包：触发条件、常用命令、能力速查，
完整参数表在 `skills/cn-reach/references/capabilities.md`。
GitHub Actions（`.github/workflows/build-skill.yml`）打出 `cn-reach-skill.zip`（附同名 `.sha256`），
与 CLI、MCP 一起发到同一个 `cn-reach vX.Y.Z` GitHub Release。解压后直接是 `SKILL.md` 与 `references/`（无额外顶层目录），放进你的 `skills/cn-reach/` 目录即可。

---

## 快速开始

零第三方依赖（纯 Python 标准库，Python ≥ 3.10）。B站部分能力带 Cookie 更稳：

```bash
# 1) 放好 cookie（含 SESSDATA）。按以下顺序找第一个存在的：
#    <工作区>/config/bilibili_cookies.txt（本工作区约定：凭据只放根 config/）
#    <仓库>/config/bilibili_cookies.txt → ~/.openclaw/secrets/bilibili-cookies.txt
#    也可用环境变量 CNREACH_BILI_COOKIE / BILI_COOKIE_FILE 直接指定

# 2) 体检：cookie / 登录态 / wbi 是否就绪
export PYTHONPATH=.
python3 -m adapters.bilibili.cli doctor
#    体检不通过时退出码为 3（不是 0），方便脚本判断

# 2.1) cookie 失效（doctor 里 logged_in=false，或接口报 -101）时扫码换新：
#    二维码 PNG 落到 <工作区>/tmp，扫完自动写回 cookie 文件（旧文件备份成 .bak-qr）
#    需要可选依赖 qrcode（pip install "qrcode[pil]"）；没装会打印登录 URL 并以退出码 4 结束
python -m adapters.bilibili.cli login

# 2.2) 看当前有哪些能力（名字 / 说明 / 是否需要登录 / 参数）
python3 -m adapters.bilibili.cli list

# 3) 搜索
python3 -m adapters.bilibili.cli search "崩坏3 爱莉希雅" --limit 5 --order pubdate

# 4) 视频详情
python3 -m adapters.bilibili.cli video BV1tXx56WECd

# 5) 字幕（无字幕时自动兜底「简介 + 热评」，并明确标记不是字幕）
python3 -m adapters.bilibili.cli subtitle BV1bU4y1s7Cr --max-chars 3000

# 6) 评论
python3 -m adapters.bilibili.cli comments BV1tXx56WECd --limit 20 --sort hot
```

所有子命令输出 JSON；错误走 stderr 并以非零码退出，错误分类为
`api / risk / network / auth / not_found`，方便上层做降级。

也可当库调用：

```python
from adapters import get_adapter

bili = get_adapter("bilibili")          # 目前唯一注册的适配器
print(bili.search("原神", limit=5)["items"][0])
```


---

## B站能力清单（29 项）

对外只暴露**能力名**，不罗列端点路径与签名细节——调用方只需要知道「能拿到什么」。
完整参数表用 `python3 -m adapters.bilibili.cli list` 查看；`*` 表示必填。

**内容取数（15 项 · 全部公开）**

| 能力 | 说明 |
|---|---|
| `search` | 按关键词搜索，支持视频 / 用户 / 直播 / 专栏 / 番剧 / 影视，可排序翻页 |
| `video` | 视频详情（标题 / UP主 / 时长 / 统计 / 分P） |
| `pages` | 分P 列表（cid / 标题 / 时长） |
| `subtitle` | 取字幕；没有字幕时兜底返回简介和热评，并用 `available` 标明不是字幕 |
| `comments` | 取评论（热评或最新） |
| `replies` | 楼中楼子评论 |
| `related` | 相关推荐视频 |
| `hot_search` | B站热搜榜（关键词 / 热度 / 跳转信息） |
| `suggest` | 搜索联想词（关键词补全候选） |
| `tags` | 视频标签列表（标签名 / 分类 / 使用与关注计数） |
| `collections` | UP主的合集 / 系列列表 |
| `collection_items` | 合集 / 系列内的视频列表 |
| `notes` | 视频的公开笔记列表（作者 / 摘要 / 点赞 / 链接） |
| `note` | 单篇公开笔记详情（正文纯文本 / 所属视频 / 作者 / 标签） |
| `note_forbid` | 视频是否禁止发布 / 展示笔记 |

**站点结构（14 项 · 全部公开）**

| 能力 | 说明 |
|---|---|
| `ranking` | 排行榜：全站或分区热榜 |
| `popular` | 综合热门 |
| `up_info` | UP主信息：昵称 / 签名 / 等级 / 头像 / 主页链接 |
| `up_videos` | UP主投稿列表 |
| `season` | 番剧 / 影视季：简介、评分、播放数与分集 |
| `dynamic` | UP主动态（视频 / 图文 / 专栏 / 转发）与互动数 |
| `bangumi_timeline` | 番剧 / 影视播出时间表（按日期分组） |
| `bangumi_rank` | 番剧 / 影视排行榜（日榜 / 周榜 / 月榜） |
| `user_articles` | UP主专栏列表 |
| `user_fav_folders` | UP主公开收藏夹列表 |
| `live_rooms` | 直播首页推荐房间（按模块分组） |
| `article_rank` | 专栏排行榜：按排名看热门专栏（标题 / 作者 / 数据） |
| `popular_series` | 每周热门系列：往期期号与主题 |
| `home_feed` | 首页推荐：当前首页推荐流的视频 |

> 写操作（投币、点赞、收藏、发评论、私信）**一个都没有**：本项目只读。
> 全部能力都不需要登录态；带 cookie 时请求更稳（`up_info` / `up_videos` 匿名请求会被 B站风控）。

---

## 平台兼容

支持 **Linux / macOS / Windows**，Python ≥ 3.10，**零第三方依赖**（只用标准库）。

- 时间统一按 **北京时间（UTC+8）** 渲染，不看本机时区 —— 三平台输出一致。
- cookie 查找顺序：环境变量 `CNREACH_BILI_COOKIE` / `BILI_COOKIE_FILE` → 工作区
  `<workspace>/config/{bilibili_cookies,bilibili,bilibili_cookie,bilibili_credential}.txt` →
  仓库 `config/` 同名文件 → 旧布局 `~/.openclaw/secrets/bilibili-cookies.txt`（只做兼容读取）；
  路径全走 `pathlib`，不硬编码 `/` 或 `\`。
- CLI 强制 UTF-8 输出，Windows 下管道/重定向时中文不乱码。
- CI 跑 **ubuntu / windows / macos** × Python **3.10 / 3.12** 六种组合。

---

## 测试

零依赖（标准库 `unittest`），CI 在 push / PR 时跑 **三平台 × 两个 Python 版本**。

```bash
# 离线单元测试（mock 掉网络层）—— 200 条（含默认跳过的联网用例）
python -m unittest discover -s tests -t . -v

# 联网冒烟测试（默认跳过，需本机有效 cookie）—— 5 条
CNREACH_LIVE=1 python -m unittest tests.test_bilibili_live -v

# 全部能力的联网验收（28 条，全部公开）
CNREACH_LIVE=1 python -m unittest tests.test_bilibili_live_capabilities -v
```

CI 分两档：

- **`ci`**（push / PR）：只跑离线单测，秒级，不联网。
- **`live-smoke`**（仅手动触发）：跑联网冒烟，失败钉钉告警。
  B站出口 IP 容易踩 `-412`，所以联网用例不进主流程。仓库 secret 配了 `BILI_COOKIE`
  会自动注入以覆盖字幕分支；没配就只跑公开接口。
  ⚠️ 定时触发已于 2026-12-12 关闭：GitHub runner 是**海外机房 IP**，几乎必然被 `-412` 挡，
  而「412 整组跳过」只覆盖老的 5 条冒烟，能力验收在海外 runner 上每天必红，只产假告警。
  真正能跑通联网冒烟的出口在国内；可在国内机器上用 cron 跑 `CNREACH_LIVE=1 python -m unittest tests.test_bilibili_live`。

测试覆盖：BV 解析、**wbi 签名（含官方文档已知向量）**、请求层错误归一化
（`-412` 风控立即失败 / 业务错误不重试）、搜索与详情归一化、字幕可用性与**语速可信度**
（含多P 按分P 时长）、无字幕兜底、评论归一化、适配器注册表、MCP stdio 协议（initialize / tools/list / tools/call）、Agent Skill 包（frontmatter / 能力表）。

> CI 只跑离线用例；联网用例依赖真实 IP 与 cookie，不进 CI（B站出口 IP 容易触发 `-412`）。

---

## 设计取向

1. **多后端路由，不重造轮子。** 每个平台是一个 adapter，背后可挂 API / CLI / MCP / 浏览器登录态；上层统一命令。
2. **失败可降级。** 一种后端不通（限流、风控、Cookie 失效），自动落到下一顺位。
3. **凭据显式。** Cookie / Token 一律走环境变量或独立凭据文件，**绝不进仓库**。
4. **只读默认，写操作显式。** 任何会改变平台状态的动作必须单独开启。
5. **结果可信度要标注。** 拿不准的数据（如字幕疑似错配）不静默返回，而是显式打上 `suspect` 标记。
6. **可诊断。** 一条命令体检所有平台当前可用的后端（`doctor`）。

---

## 目录结构

```
cn-reach/
├── adapters/
│   ├── __init__.py            # 适配器注册表 + get_adapter()
│   ├── bilibili/              # ✅ B站（只读，29 项能力）
│   │   ├── client.py          # 请求层：cookie / 重试退避 / wbi 签名 / 错误归一化
│   │   ├── login.py           # 扫码登录：换新 cookie（二维码 → 轮询 → 写回 .bak-qr 备份）
│   │   ├── pb.py              # protobuf 极简解码（弹幕用，零依赖手写）
│   │   ├── adapter.py         # 适配层：能力分发 / doctor / 老版本 API
│   │   ├── capabilities/      # 能力注册表（对外只暴露能力，不暴露端点）
│   │   │   ├── spec.py        #   Capability / Param 契约
│   │   │   ├── content.py     #   内容取数 15 项
│   │   │   ├── site.py        #   站点结构 14 项
│   │   │   └── account.py     #   已下线（空壳，无能力）
│   │   ├── cli.py             # 命令行：按注册表自动生成子命令
│   │   └── mcp.py             # MCP stdio server：能力注册表 → 29 个 MCP 只读工具
│   └── <platform>/            # 其它平台照此新增
├── tests/
│   ├── test_bilibili_unit.py              # 离线单元测试（mock 网络，38 条）
│   ├── test_bili_login.py                 # 扫码登录 15 条
│   ├── test_bili_content.py               # 内容能力 34 条
│   ├── test_bili_site.py                  # 站点能力 43 条
│   ├── test_bili_contract.py              # 能力契约 16 条
│   ├── test_bili_mcp.py                   # MCP stdio server 14 条
│   ├── test_bilibili_live.py              # 联网冒烟（默认跳过，5 条）
│   └── test_bilibili_live_capabilities.py # 全部能力联网验收（默认跳过，28 条）
├── docs/
│   └── adding-a-platform.md   # 新增平台适配器的规范
├── skills/cn-reach/
│   ├── SKILL.md               # Agent Skill（触发条件、常用命令、能力速查）
│   └── references/capabilities.md  # 29 项能力参数表
├── CHANGELOG.md              # 版本变更记录（Release 正文来源）
└── README.md
```

---

## 参考项目与致谢

`cn-reach` 站在这些项目的肩膀上。以下为**思路与代码来源**，均为 MIT 许可：

| 项目 | 借鉴了什么 |
|---|---|
| [yehuoshun/bili-digest](https://github.com/yehuoshun/bili-digest) | 适配器的原点：BV 解析、wbi 签名取字幕、**无字幕时用「简介 + 热评」兜底**、中文（含 `ai-zh`）字幕优先的选取策略 |
| [yehuoshun/interest-radar](https://github.com/yehuoshun/interest-radar) | 请求层范式：**指数退避 / 429 尊重 Retry-After / -412 与 `v_voucher` 风控熔断**；wbi 搜索接口（`wbi/search/type`）；字幕**可信度校验**（按语速 3~15 字/秒判定，两次结果不一致即判不可信） |
| [Panniantong/Agent-Reach](https://github.com/Panniantong/Agent-Reach) | 整体设计口径：多后端路由、`doctor` 体检、平台矩阵命名（项目名与之成对） |
| [zackchewa/awesome-china-mcp](https://github.com/zackchewa/awesome-china-mcp) | 国内 MCP 生态索引，平台覆盖面的对标参照 |

> 一个踩过的坑（来自 interest-radar 的实测）：旧接口 `x/player/v2` **不带 wbi 签名会返回别的视频的字幕**。
> `cn-reach` 只用签名接口 `x/player/wbi/v2`，并保留「语速合理性」二次校验。

---

## 参与贡献

- 缺一个平台适配器？见 [`docs/adding-a-platform.md`](docs/adding-a-platform.md)。
- 发现某平台有更好的现成后端（CLI / MCP / API）？开 issue 贴上链接。
- **禁止**提交任何 Cookie、Token、账号或抓取到的用户隐私数据。

---

## 相关项目

- [Agent-Reach](https://github.com/Panniantong/Agent-Reach) — 海外平台能力路由器
- [Awesome China MCP](https://github.com/zackchewa/awesome-china-mcp) — 国内 MCP Server 索引
- [bili-digest](https://github.com/yehuoshun/bili-digest) — B站视频摘读
- [interest-radar](https://github.com/yehuoshun/interest-radar) — 每日 B站兴趣雷达

---

## 免责声明

**本项目是非官方个人项目，与哔哩哔哩及本项目接入的任何平台均无关联、未获授权。**

- 只做**只读**查阅：不提供任何写操作；不支持下载音视频、不获取付费/会员专享内容、不绕过验证码与风控、不做批量采集。
- 请仅用于查看你自己有权查看的公开内容与你自己账号的数据，并自行控制调用频率。
- 使用本项目的一切后果由使用者自行承担。Cookie 由你自己保管，**绝不要提交到仓库**。

完整说明（技术边界、使用者责任、无担保、权利人联系方式）见 [`DISCLAIMER.md`](DISCLAIMER.md)。

---

## License

[MIT](LICENSE)
