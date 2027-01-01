# 测试与验收

## 测试

零依赖（标准库 `unittest`），CI 在 push / PR 时跑 **三平台 × 两个 Python 版本**。

```bash
# 离线单元测试（mock 掉网络层）—— 281 条（含默认跳过的联网用例 38 条）
python -m unittest discover -s tests -t . -v

# B站联网冒烟测试（默认跳过，需本机有效 cookie）—— 5 条
CNREACH_LIVE=1 python -m unittest tests.test_bilibili_live -v

# B站全部能力的联网验收（默认跳过）—— 28 条
CNREACH_LIVE=1 python -m unittest tests.test_bilibili_live_capabilities -v

# 小黑盒匿名只读联网冒烟（默认跳过，不需要任何凭据）—— 5 条
CNREACH_LIVE=1 python -m unittest tests.test_heybox_live -v
```

CI 分两档：

- **`ci`**（push / PR）：只跑离线单测，秒级，不联网。
- **`live-smoke`**（仅手动触发）：跑联网冒烟，失败钉钉告警。
  B站出口 IP 容易踩 `-412`，所以联网用例不进主流程。仓库 secret 配了 `BILI_COOKIE`
  会自动注入以覆盖字幕分支；没配就只跑公开接口。
  ⚠️ 定时触发已于 2026-12-12 关闭：GitHub runner 是**海外机房 IP**，几乎必然被 `-412` 挡，
  而「412 整组跳过」只覆盖老的 5 条冒烟，能力验收在海外 runner 上每天必红，只产假告警。
  真正能跑通联网冒烟的出口在国内；可在国内机器上用 cron 跑 `CNREACH_LIVE=1 python -m unittest tests.test_bilibili_live`。

测试覆盖：BV 解析、**wbi 签名（含官方文档已知向量）**、cookie 路径发现（环境变量 / 工作区 / 仓库 / 旧布局优先级）与冻结根目录、小黑盒 hkey 签名向量与请求节流、统一 CLI / MCP 多平台路由、请求层错误归一化
（`-412` 风控立即失败 / 业务错误不重试）、搜索与详情归一化、字幕可用性与**语速可信度**
（含多P 按分P 时长）、无字幕兜底、评论归一化、适配器注册表、MCP stdio 协议（initialize / tools/list / tools/call）、小黑盒能力归一化与契约、Agent Skill 包（frontmatter / 能力表 49 行）。

> CI 只跑离线用例；联网用例依赖真实 IP 与 cookie，不进 CI（B站出口 IP 容易触发 `-412`）。

---
