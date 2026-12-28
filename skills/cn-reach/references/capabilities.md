# cn-reach 能力参数表（29 项）

与 `cn-reach list` 输出一致：`*` = 必填；有默认值的写 `=默认`。全部为公开只读能力。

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

## 例子

- `cn-reach search "关键词" --limit 5`
- `cn-reach video BV1tXx56WECd`
- `cn-reach subtitle BV1bU4y1s7Cr --max-chars 3000`
- `cn-reach comments BV1tXx56WECd --limit 20 --sort hot`

参数名里的下划线在命令行写连字符：`page_size` → `--page-size`。
