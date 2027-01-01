# 目录结构

## 目录结构

```
cn-reach/
├── adapters/
│   ├── __init__.py            # 适配器注册表 + get_adapter()
│   ├── cli.py                 # 统一 CLI：多平台能力路由（cn-reach <platform> <能力>）
│   ├── mcp.py                 # 统一 MCP stdio server：49 个只读工具（平台前缀）
│   ├── bilibili/              # ✅ B站（只读，29 项能力）
│   │   ├── client.py          # 请求层：cookie / 重试退避 / wbi 签名 / 错误归一化
│   │   ├── login.py           # 扫码登录：换新 cookie（二维码 → 轮询 → 写回 .bak-qr 备份）
│   │   ├── pb.py              # protobuf 极简解码（弹幕用，零依赖手写）
│   │   ├── adapter.py         # 适配层门面：能力分发 / doctor / 老版本 API（公开名保留）
│   │   ├── adapter_lib/       # adapter.py 拆出的实现（common / core / media / search）
│   │   ├── capabilities/      # 能力注册表（对外只暴露能力，不暴露端点）
│   │   │   ├── spec.py        #   Capability / Param 契约
│   │   │   ├── content.py     #   内容取数 15 项（门面，实现拆到 content_lib/）
│   │   │   ├── site.py        #   站点结构 14 项（门面，实现拆到 site_lib/）
│   │   │   ├── content_lib/   #   collections / comments / common / discovery / notes / registry
│   │   │   ├── site_lib/      #   articles / common / dynamic / live / pgc / ranking / registry / space
│   │   │   └── account.py     #   已下线（空壳，无能力）
│   │   ├── cli.py             # 平台专用 CLI（保留兼容，转发统一 CLI）
│   │   └── mcp.py             # 兼容入口：转发统一 MCP
│   ├── heybox/                # ✅ 小黑盒（匿名只读，20 项能力）
│   │   ├── client.py          # 请求层：hkey 签名 / 0.8s 节流 / 错误归一化
│   │   ├── signing.py         # 纯标准库 hkey 签名
│   │   ├── normalize.py       # 帖子 / 游戏 / 用户 / 话题 / 时间归一化
│   │   ├── adapter.py         # 适配层：能力分发 / doctor
│   │   └── capabilities/      # 能力注册表
│   │       ├── spec.py        #   Capability / Param 契约
│   │       ├── _shared.py     #   公共辅助
│   │       ├── content.py     #   内容与社区 10 项（门面，实现拆到 content_lib/）
│   │       ├── content_lib/   #   community / registry / search
│   │       ├── games.py       #   游戏 5 项
│   │       ├── users.py       #   用户 2 项
│   │       └── matches.py     #   赛事 3 项
│   └── <platform>/            # 其它平台照此新增
├── tests/
│   ├── _bili_site_fixtures.py              # B站站点测试公共夹具
│   ├── test_bilibili_unit.py               # B站请求层 / 签名单元测试（12 条）
│   ├── test_bilibili_unit_api.py           # B站请求层 API 单元测试（15 条）
│   ├── test_bilibili_unit_config.py        # cookie 路径 / 冻结根目录 / 注册表（13 条）
│   ├── test_bili_login.py                  # 扫码登录（16 条）
│   ├── test_bili_content.py                # B站内容能力（13 条）
│   ├── test_bili_content_collections.py    # 合集（5 条）
│   ├── test_bili_content_comments.py       # 评论（4 条）
│   ├── test_bili_content_discovery.py      # 发现（6 条）
│   ├── test_bili_content_notes.py          # 公开笔记（6 条）
│   ├── test_bili_site.py                   # B站站点能力（10 条）
│   ├── test_bili_site_dynamic.py           # 动态（5 条）
│   ├── test_bili_site_misc.py              # 杂项（9 条）
│   ├── test_bili_site_pgc.py               # 番剧 / 影视（7 条）
│   ├── test_bili_site_ranking.py           # 榜单（4 条）
│   ├── test_bili_site_space.py             # UP主空间（8 条）
│   ├── test_bili_contract.py               # B站能力契约（16 条）
│   ├── test_bili_mcp.py                    # B站 MCP 兼容入口（5 条）
│   ├── test_bili_account.py                # 账号占位（0 条）
│   ├── test_bilibili_live.py               # B站联网冒烟（默认跳过，5 条）
│   ├── test_bilibili_live_capabilities.py  # B站全部能力联网验收（默认跳过，28 条）
│   ├── test_heybox_unit.py                 # 小黑盒签名 / 请求 / 归一化单元测试（22 条）
│   ├── test_heybox_contract.py             # 小黑盒能力契约（11 条）
│   ├── test_heybox_content.py              # 小黑盒内容与社区（13 条）
│   ├── test_heybox_content_games.py        # 小黑盒游戏（5 条）
│   ├── test_heybox_content_users.py        # 小黑盒用户（7 条）
│   ├── test_heybox_live.py                 # 小黑盒联网冒烟（默认跳过，5 条）
│   ├── test_cli.py                         # 统一 CLI（12 条）
│   ├── test_mcp.py                         # 统一 MCP stdio server（14 条）
│   └── test_skill_package.py               # Skill 包（5 条）
├── docs/
│   ├── adding-a-platform.md   # 新增平台适配器的规范
│   ├── getting-started.md     # 获取 CLI（含 MCP / Skill 版）
│   ├── bilibili-capabilities.md
│   ├── heybox-capabilities.md
│   ├── testing.md             # 测试与验收
│   ├── structure.md           # 本文件
│   └── acknowledgements.md    # 参考项目与致谢
├── skills/cn-reach/
│   ├── SKILL.md               # Agent Skill（触发条件、常用命令、能力速查）
│   └── references/capabilities.md  # 49 项能力参数表
├── CHANGELOG.md               # 版本变更记录（Release 正文来源）
├── Agent.md                   # 仓库约定（300 行上限等）
└── README.md
```

---

> 超过 300 行的源码按职责拆到同名 `*_lib/` 子包，原模块只保留门面与公开名再导出；
> 超过 300 行的测试按测试类拆成同目录的 `test_*_<主题>.py`。
