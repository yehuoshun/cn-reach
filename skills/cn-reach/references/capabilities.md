# cn-reach 能力参数表（49 项）

与 `cn-reach list` 输出一致（每行带 `platform` 字段）：`*` = 必填；有默认值的写 `=默认`。全部为公开只读能力。

## B站 / Bilibili（29 项）

| 能力 | 说明 | 参数 |
|---|---|---|
| `search` | 按关键词搜索，支持视频 / 用户 / 直播 / 专栏 / 番剧 / 影视，可排序翻页 | `keyword*` (str), `search_type` (str) = video, `page` (int) = 1, `page_size` (int) = 20, `order` (str) = totalrank, `limit` (int) = 20 |
| `video` | 视频详情（标题/UP主/时长/统计/分P） | `target*` (str) |
| `subtitle` | 取字幕；没有字幕时兜底返回简介和热评 | `target*` (str), `cid` (int), `max_chars` (int) |
| `comments` | 取评论（热评或最新） | `target*` (str), `limit` (int) = 20, `sort` (str) = hot |
| `pages` | 分P 列表（cid / 标题 / 时长） | `target*` (str) |
| `replies` | 楼中楼子评论（不给 root 时自动挑一条有回复的热评） | `target*` (str), `root` (int), `limit` (int) = 20 |
| `related` | 相关推荐视频 | `target*` (str), `limit` (int) = 20 |
| `hot_search` | B站热搜榜（关键词 / 热度 / 跳转信息，匿名可用） | `limit` (int) = 10 |
| `suggest` | 搜索联想词（关键词补全候选，匿名可用） | `keyword*` (str), `limit` (int) = 10 |
| `tags` | 视频标签列表（标签名 / 分类 / 使用与关注计数） | `target*` (str) |
| `collections` | UP主的合集 / 系列列表 | `mid*` (int), `page` (int) = 1, `page_size` (int) = 20, `limit` (int) = 20 |
| `collection_items` | 合集 / 系列内的视频列表 | `mid*` (int), `collection_id*` (int), `kind` (str) = season, `page` (int) = 1, `page_size` (int) = 20 |
| `notes` | 稿件的公开笔记列表（标题 / 作者 / 点赞 / 链接，匿名可用） | `target*` (str), `page` (int) = 1, `page_size` (int) = 20 |
| `note` | 单篇公开笔记内容（标题 / 作者 / 正文纯文本 / 标签） | `cvid*` (str) |
| `note_forbid` | 稿件是否禁止添加笔记 | `target*` (str) |
| `ranking` | 排行榜：按分区看全站/分区热榜（rid=0 为全站） | `rid` (int) = 0, `limit` (int) = 50 |
| `popular` | 综合热门：全站当前热门视频列表 | `page` (int) = 1, `page_size` (int) = 20 |
| `up_info` | UP主信息：昵称 / 签名 / 等级 / 头像 / 主页链接 | `mid*` (int) |
| `up_videos` | UP主投稿：按发布时间倒序列出该UP主的视频 | `mid*` (int), `page` (int) = 1, `page_size` (int) = 20 |
| `season` | 番剧/影视季：简介、评分、播放数与分集列表 | `season_id` (int), `ep_id` (int) |
| `dynamic` | UP主动态：最新动态（视频/图文/专栏/转发）与互动数 | `mid*` (int), `offset` (str) = , `limit` (int) = 20 |
| `bangumi_timeline` | 番剧时间表：按日期列出每天更新与开播的番剧 | `types` (int) = 1, `before` (int) = 3, `after` (int) = 3 |
| `bangumi_rank` | 番剧排行榜：按榜单周期与类型看排名、评分与新集 | `day` (int) = 3, `season_type` (int) = 1, `limit` (int) = 50 |
| `user_articles` | UP主专栏 / 笔记列表（标题 / 摘要 / 作者 / 链接） | `mid*` (int), `page` (int) = 1, `page_size` (int) = 20 |
| `user_fav_folders` | UP主公开收藏夹列表（夹名 / 条目数 / 创建时间） | `up_mid*` (int), `page` (int) = 1, `page_size` (int) = 20 |
| `live_rooms` | 直播首页房间列表（分区推荐、人气、区名） | `limit` (int) = 20 |
| `article_rank` | 专栏排行榜：按排名列出热门专栏（标题 / 作者 / 数据） | `limit` (int) = 20 |
| `popular_series` | 每周热门系列：按周列出往期期号与主题 | `limit` (int) = 20 |
| `home_feed` | 首页推荐：当前首页推荐流的视频（每次结果不同） | `limit` (int) = 10 |

## 小黑盒 / HeyBox（20 项 · 匿名只读）

| 能力 | 说明 | 参数 |
|---|---|---|
| `search` | 关键词搜索：综合 / 帖子 / 游戏（可筛排序、时间、游戏类型、筛选词） | `keyword*` (str), `search_type` (str) = general, `limit` (int) = 20, `offset` (int) = 0, `sort` (str) = , `time_range` (str) = , `game_type` (str) = , `filter_tag` (str) = |
| `suggest` | 搜索框联想词 | `keyword*` (str), `limit` (int) = 10 |
| `hot_search` | 搜索页热搜词 / 推荐词 | `limit` (int) = 10 |
| `feed` | 首页推荐流（帖子） | `limit` (int) = 20, `offset` (int) = 0 |
| `banner` | 社区轮播：热门板块 / 已订阅板块 | （无） |
| `topic_categories` | 社区树：近期热门 / 为你推荐 / 我的偏好板块 | （无） |
| `topic_menu` | 板块详情页顶部菜单 | `topic_id*` (int) |
| `topic_feeds` | 板块帖子流 | `topic_id*` (int), `limit` (int) = 20, `offset` (int) = 0, `sort` (str) = |
| `related` | 帖子相关推荐：相似帖 + 相关板块 | `link_id*` (str), `limit` (int) = 10 |
| `wiki_search` | Wiki（攻略站）搜索 | `keyword*` (str), `limit` (int) = 20, `offset` (int) = 0 |
| `hot_games` | 热门游戏榜（评分 / 在线人数 / 价格 / 发售日） | `limit` (int) = 20, `offset` (int) = 0 |
| `game` | 游戏详情：评分 / 评价统计 / 价格 / 截图 / 标签 / 所在板块 | `appid*` (int) |
| `game_infos` | 批量取游戏基础信息（逗号分隔 appid） | `appids*` (str) |
| `game_intro` | 游戏简介与配置要求（纯文本） | `steam_appid*` (int) |
| `game_posts` | 游戏的盒友评价（含打分与游玩时长） | `appid*` (int), `limit` (int) = 20, `offset` (int) = 0 |
| `user` | 用户主页资料：等级 / 签名 / IP 属地 / 关注与粉丝统计 | `userid*` (str) |
| `user_posts` | 用户发布的帖子列表 | `userid*` (str), `limit` (int) = 20, `offset` (int) = 0 |
| `match_games` | 赛事中心：支持赛事模块的游戏列表 | （无） |
| `match_leagues` | 某游戏的联赛列表（含起止时间与参赛队数） | `appid*` (int) |
| `match_list` | 赛程列表（建议传 match_leagues 返回的 league_id） | `appid*` (int), `league_id` (str) = , `limit` (int) = 20, `offset` (int) = 0 |

## 例子

- `cn-reach bilibili search "关键词" --limit 5`
- `cn-reach bilibili video BV1tXx56WECd`
- `cn-reach bilibili subtitle BV1bU4y1s7Cr --max-chars 3000`
- `cn-reach heybox search "黑神话" --search-type link`
- `cn-reach heybox game 2358720`
- `cn-reach heybox match_games`

参数名里的下划线在命令行写连字符：`page_size` → `--page-size`。
不写平台时旧写法默认 bilibili；MCP 工具名带平台前缀（`bilibili_*` / `heybox_*`）。
