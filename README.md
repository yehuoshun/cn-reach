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
| **小黑盒 / HeyBox** | 搜索、首页/板块流、相关推荐、攻略站 Wiki、热门游戏榜、游戏详情、简介与盒友评价、用户主页与投稿、赛事游戏/联赛/赛程等 **20 项能力**（匿名只读） | 匿名公开 web API（hkey 签名，零凭据） | ✅ 可用 |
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


## 详细文档

- [获取 CLI（含 MCP / Skill 版）](docs/getting-started.md)
- [B 站能力清单](docs/bilibili-capabilities.md)
- [小黑盒能力清单](docs/heybox-capabilities.md)
- [测试与验收](docs/testing.md)
- [目录结构](docs/structure.md)
- [参考项目与致谢](docs/acknowledgements.md)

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

## 设计取向

1. **多后端路由，不重造轮子。** 每个平台是一个 adapter，背后可挂 API / CLI / MCP / 浏览器登录态；上层统一命令。
2. **失败可降级。** 一种后端不通（限流、风控、Cookie 失效），自动落到下一顺位。
3. **凭据显式。** Cookie / Token 一律走环境变量或独立凭据文件，**绝不进仓库**。
4. **只读默认，写操作显式。** 任何会改变平台状态的动作必须单独开启。
5. **结果可信度要标注。** 拿不准的数据（如字幕疑似错配）不静默返回，而是显式打上 `suspect` 标记。
6. **可诊断。** 一条命令体检所有平台当前可用的后端（`doctor`）。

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
