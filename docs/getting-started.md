# 获取 CLI（含 MCP / Skill 版）

## 获取 CLI

GitHub Actions（`.github/workflows/build-cli.yml`）用 PyInstaller 打三平台单文件 CLI：
push `main` / PR / 手动触发的产物在该次 run 的 **Artifacts** 里
（`cn-reach-linux-x86_64.zip` / `cn-reach-windows-x86_64.zip` / `cn-reach-macos-x86_64.zip`，旁边带同名 `.sha256`），
推 `v*` tag 会触发 `.github/workflows/release.yml`，把 CLI 和 MCP 的 6 个 zip 与 Skill 包发到同一个 `cn-reach vX.Y.Z` GitHub Release（changelog 见 [CHANGELOG.md](CHANGELOG.md)）。解压后得到 `cn-reach`（Windows 为 `cn-reach.exe`），下载即用，不需要 Python：

```bash
./cn-reach platforms
./cn-reach list                      # 所有平台的能力
./cn-reach list heybox               # 只看小黑盒
./cn-reach bilibili search "关键词" --limit 5
./cn-reach heybox search "黑神话" --search-type link
```

本地也可 `pip install .` 后直接用 `cn-reach` 命令（Python ≥ 3.10，零第三方依赖）。
旧写法 `./cn-reach search "关键词"` 仍可用（不写平台默认 bilibili）。
打包版凭据优先看 `CNREACH_BILI_COOKIE` / `BILI_COOKIE_FILE` 环境变量，其次看 exe 同目录的 `config/bilibili_cookies.txt`。

### MCP 版（stdio）

49 项能力（B站 29 + 小黑盒 20）也提供 MCP stdio server（一个能力 = 一个只读工具，工具名带平台前缀，如 `bilibili_search` / `heybox_search`，参数与 CLI 一致）。
GitHub Actions（`.github/workflows/build-mcp.yml`）打出三平台 zip 包
`cn-reach-mcp-linux-x86_64.zip` / `cn-reach-mcp-windows-x86_64.zip` / `cn-reach-mcp-macos-x86_64.zip`（旁边带同名 `.sha256`）；
与 CLI 同版本发布：`release.yml` 会把它一起发到同一个 `cn-reach vX.Y.Z` GitHub Release。解压后得到 `cn-reach-mcp`（Windows 为 `cn-reach-mcp.exe`）。本地 `pip install .` 后有 `cn-reach-mcp` 命令，
也可 `python -m adapters.mcp`（`python -m adapters.bilibili.mcp` 仍可用，转发到统一 server）。

MCP 客户端配置（`command` 指向下载的可执行文件即可，不需要 `args`）：

```json
{
  "mcpServers": {
    "cn-reach": { "command": "C:/path/to/cn-reach-mcp.exe" }
  }
}
```

握手走 JSON-RPC 2.0 over stdio（newline-delimited），`tools/list` 列出 49 个工具，`tools/call` 返回 JSON 文本。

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

# 2) 体检：所有平台（bilibili cookie/登录态/wbi + heybox 匿名链路）
export PYTHONPATH=.
python3 -m adapters.cli doctor
#    只体检一个平台：python3 -m adapters.cli bilibili doctor
#    体检不通过时退出码为 3（不是 0），方便脚本判断

# 2.1) B站 cookie 失效（doctor 里 logged_in=false，或接口报 -101）时扫码换新：
#    二维码 PNG 落到 <工作区>/tmp，扫完自动写回 cookie 文件（旧文件备份成 .bak-qr）
#    需要可选依赖 qrcode（pip install "qrcode[pil]"）；没装会打印登录 URL 并以退出码 4 结束
python -m adapters.cli login

# 2.2) 看当前有哪些能力（名字 / platform / 说明 / 是否需要登录 / 参数）
python3 -m adapters.cli list              # 49 项，所有平台
python3 -m adapters.cli list heybox       # 只看小黑盒

# 3) B站搜索（不写平台时旧写法默认 bilibili）
python3 -m adapters.cli bilibili search "崩坏3 爱莉希雅" --limit 5 --order pubdate
python3 -m adapters.cli video BV1tXx56WECd

# 4) B站字幕（无字幕时自动兜底「简介 + 热评」，并明确标记不是字幕）与评论
python3 -m adapters.cli subtitle BV1bU4y1s7Cr --max-chars 3000
python3 -m adapters.cli comments BV1tXx56WECd --limit 20 --sort hot

# 5) 小黑盒（匿名只读，不需要任何凭据）
python3 -m adapters.cli heybox search "黑神话" --search-type link
python3 -m adapters.cli heybox game 2358720
python3 -m adapters.cli heybox feed --limit 10
```

所有子命令输出 JSON；错误走 stderr 并以非零码退出，错误分类为
`api / risk / network / auth / not_found`，方便上层做降级。

也可当库调用：

```python
from adapters import get_adapter

bili = get_adapter("bilibili")
heybox = get_adapter("heybox")
print(bili.search("原神", limit=5)["items"][0])
print(heybox.call("hot_games", limit=5)["items"][0])
```


---
