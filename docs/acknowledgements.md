# 参考项目与致谢

## 参考项目与致谢

`cn-reach` 站在这些项目的肩膀上。以下为**思路与代码来源**，均为 MIT 许可：

| 项目 | 借鉴了什么 |
|---|---|
| [yehuoshun/bili-digest](https://github.com/yehuoshun/bili-digest) | 适配器的原点：BV 解析、wbi 签名取字幕、**无字幕时用「简介 + 热评」兜底**、中文（含 `ai-zh`）字幕优先的选取策略 |
| [yehuoshun/interest-radar](https://github.com/yehuoshun/interest-radar) | 请求层范式：**指数退避 / 429 尊重 Retry-After / -412 与 `v_voucher` 风控熔断**；wbi 搜索接口（`wbi/search/type`）；字幕**可信度校验**（按语速 3~15 字/秒判定，两次结果不一致即判不可信） |
| [Panniantong/Agent-Reach](https://github.com/Panniantong/Agent-Reach) | 整体设计口径：多后端路由、`doctor` 体检、平台矩阵命名（项目名与之成对） |
| [zackchewa/awesome-china-mcp](https://github.com/zackchewa/awesome-china-mcp) | 国内 MCP 生态索引，平台覆盖面的对标参照 |
| 工作区 `code/heybox-api/` | 小黑盒公开接口调研：hkey 签名算法、匿名可访问的只读能力面 |

> 一个踩过的坑（来自 interest-radar 的实测）：旧接口 `x/player/v2` **不带 wbi 签名会返回别的视频的字幕**。
> `cn-reach` 只用签名接口 `x/player/wbi/v2`，并保留「语速合理性」二次校验。

---
