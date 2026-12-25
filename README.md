# 书影 · 出版物情报聚合站（Books & Screen Intel）

> **2026-12-20 六站更新**　[本机入口](http://127.0.0.1:8792/) · [逐源审计](../deliverables/intel-suite-20261220/report.html) · [界面预览](../deliverables/intel-suite-20261220/preview.html)
>
> 配置 125 个来源，启用 121 个。本轮新增 12 个，包括Good e-Reader、The Publishing Post、Books+Publishing、国际出版商协会 · IPA、The Book Review India、Filmmaker Magazine、Asian Review of Books、Singapore Unbound · SUSPECT、Sprinter Australia、Gramedia Blog、Africa Print、The Type · 文字设计。单源刷新只限定网络批次，目录同步始终使用完整配置。对公开订阅的加密连接中断，允许按原网址回退重试，不改访问权限。
>
> 默认使用浅色报刊版式，可在页首切换深色。选择「信源体检」查看本站最近采集状态，按异常、新增、变更或停用筛选。文末旧版实测数字仅对应各自的测试时间。[界面维护说明](../tools/intel-suite/README.md)

> 出版业 · 新书与书评 · 剧集与改编 · 桌面出版与印艺 —— 把散落在全球行业刊物、书评媒体、影视媒体与官方公告里的信号，收进同一张桌面。
> 本地优先：**一个 Python 标准库进程 + SQLite + 原生 JS 前端**，无 npm、无构建步骤、无外部 CDN；默认只监听 `127.0.0.1:8792`。

![主界面](docs/screenshots/desktop-main.png)

| 国际消息（按地区） | 每日简报（可打印/存 PDF） |
|---|---|
| ![国际消息](docs/screenshots/world-main.png) | ![每日简报](docs/screenshots/desktop-briefing.png) |

| 信源看板 | 搜索汇总 |
|---|---|
| ![信源看板](docs/screenshots/desktop-sources.png) | ![搜索](docs/screenshots/desktop-search.png) |

| 欧洲地区视图 | 移动端（国际消息） |
|---|---|
| ![欧洲](docs/screenshots/world-europe.png) | ![移动端](docs/screenshots/world-mobile.png) |

---

## 1. 立即使用

```text
双击 <WORKSPACE>\agentworkplace3\bookscreen-intel\start.vbs   # 无窗口后台启动（C:\py\pythonw.exe）
或    <WORKSPACE>\agentworkplace3\bookscreen-intel\run.bat      # 前台运行，看日志
```

- 首页情报流：<http://127.0.0.1:8792/>
- 国际消息：<http://127.0.0.1:8792/world.html>
- 每日简报：<http://127.0.0.1:8792/briefing.html>（可打印 / 存 PDF）
- 信源看板：<http://127.0.0.1:8792/sources.html>
- 健康检查：`curl http://127.0.0.1:8792/api/health`

启动后后台线程会立即跑一轮抓取（到期才抓，手动刷新为全量），之后每 15 分钟巡检一次；每个源按 `refresh_minutes` 到期抓取，失败自动指数退避（`fail_count` 最多 5 倍间隔）。**当前未添加开机自启/守护**，需要时手动启动即可。

---

## 2. 四大板块 + 国际消息

| 板块 | 覆盖 | 代表信源 |
|---|---|---|
| **出版业** | 出版机构、书业市场、版权交易、学术出版、自出版、书展、政策公告 | Publishers Weekly（综合/童书/数字/新书目录）、Publishing Perspectives、The New Publishing Standard、The Scholarly Kitchen、STM Publishing News、Livres Hebdo、Börsenblatt、新文化、中国出版传媒商报、中国新闻出版广电报、国家新闻出版署（业务动态/通知公示）、中央社文化、WIPO News 等 |
| **新书与书评** | 新书发布、书评与访谈、类型文学（科幻/奇幻/推理）、文学杂志、阅读榜单 | Literary Hub、The Millions、Electric Literature、Book Riot、CrimeReads、Locus、Reactor、Grimdark Magazine、Fantasy Hive、The Guardian Books、NYT Books、LA Times Books、NPR Books、The Paris Review、Words Without Borders、Strange Horizons、Clarkesworld、BookPage、Tor Online、CBC Books、El País Cultura、elDiario Libros、ANSA Cultura、la Repubblica Cultura、Le Monde Livres、Le Figaro Livres、Booklips.pl、The Hindu Books、Hindustan Times Books、Letras Libres、ArabLit、Brittle Paper、Afrocritik、La Nación / Clarín Cultura、El Tiempo Cultura 等 |
| **剧集与改编** | 剧集开发/续订/取消、选角与制作、流媒体与收视、影视/漫画改编、动画番剧 | Deadline TV/Film、Variety TV、Variety、The Hollywood Reporter TV、TVLine、IndieWire、Collider、TheWrap、Bleeding Cool、C21Media、Kidscreen、Realscreen、World Screen、Anime News Network、Anime!Anime!、Soompi、The Hindu Entertainment、TV Tonight、Den of Geek、/Film、What's on Netflix、BBC Entertainment & Arts、中国新闻网文化 等 |
| **桌面出版与印艺** | 排版工具与工作流（InDesign/LaTeX/Overleaf）、字体排印、印刷生产、创意设计 | The CreativePro Podcast、PRINT Magazine（暂被 WAF 403）、I Love Typography、Google Fonts Blog、LaTeX Project News、Overleaf Blog、Smashing Magazine、Creative Bloq、Creative Boom、Design Observer、Printing Impressions、Print Business、PrintAction、Print21、In-Plant Impressions、Signs of the Times 等 |
| **国际消息（`/world.html`）** | 中国大陆以外的一手公开信源，按 10 个地区（欧洲、北美、东亚、南亚、东南亚、中东与北非、非洲、拉美、大洋洲、国际组织）浏览，默认 7 天窗口 | 21 个新增国际源：El País、ABC、elDiario、ANSA、la Repubblica、Le Monde、Le Figaro、Booklips.pl、Kommersant、WIPO、CBC Books、Soompi、The Hindu、Hindustan Times、ArabLit、Brittle Paper、Afrocritik、Letras Libres、El Tiempo；加上既有的 Livres Hebdo、Börsenblatt、新文化、La Nación、Clarín、BBC、C21、TV Tonight 等 |

**信源规模（2026-12-20）** 共配置 125 个来源，启用 121 个，包括 117 个 RSS/Atom 与 4 个网页列表。4 个停用源仍保留历史数据。已启用的来源中，新书与书评 46 个，剧集与改编 28 个，出版业 29 个，桌面出版与印艺 18 个，涉及 11 个语种或语言变体。
分类词表 **17 个主题 / 1,616 个关键词**（英、中、日、法、德、西、葡、意、俄多语种），实体词表 **279 个**；地区映射在 `config/regions.json`。

**原有中文源（5 个，本轮另增 The Type）**：中国新闻出版广电报（最新 2026-12-18）、国家新闻出版署业务动态/通知公示、中国出版传媒商报（站点列表偏旧约 2026-09）、中央社文化（TW）。台湾/香港计入东亚，但不属于中国大陆；`/world.html` 以 `intl=1` 排除 `country=CN`。

**国际消息当前覆盖（7 天窗口，2026-12-20 12:47 本地）**：国际报道 779 条 / 89 个活跃国际信源 / 8 个地区有更新——北美 455、欧洲 169、东亚 44、大洋洲 36、南亚 29、拉美 28、非洲 13、中东与北非 5；东南亚 0、国际组织 0（WIPO 最新 2026-11-18，7 天窗外）。24h 全站 176 条 / 42 源；3 天 606 条 / 576 链 / 80 源（screen 286、books 202、publishing 95、dtp 23）；7 天 811 条 / 92 源。库内合计 1,482 条（主题门控软隐藏 216 条，可见 1,266 条）。
扩源前记录的信源健康为 110 成功 / 1 失败（`printmag` 返回 `http-403`，WAF 限流，保留启用并自动退避重试）。首轮 91 源 90 成功；新增 21 个国际源首轮 20 成功 / 1 失败（`lefigaro-livres` 经代理 SSL 失败，改直连 `proxy:false` 后 15 条入库成功）。

**已停用（保留配置）**
- `folha-ilustrada`（巴西综合娱乐噪声高，信号密度低）
- `hani-culture`（韩国 The Hankyoreh 文化 RSS 无发布时间，回退抓取时间会污染时间线；韩国内容由有日期的 Soompi 覆盖）
- 候选探测但未接入（已在 `tools/probe_intl*.py` 留证）：东南亚 Jakarta Post / CNA / VNExpress / Bangkok Post / The Star 等多为综合生活娱乐或已失效；中东多数综合源（Asharq Al-Awsat、Middle East Eye）非出版垂直，仅保留 ArabLit。`/world.html` 的东南亚标签会显示空状态与原因。

> 为什么有网页列表源：中国出版传媒商报、中国新闻出版广电报、国家新闻出版署没有稳定 RSS，用 `kind: "html"` 的通用列表正则适配器直接解析。

---

## 3. 功能

### 情报流（首页 `/`）
- **默认 3 天窗口**（可切 24 小时 / 3 天 / 7 天 / 30 天 / 全部），时间按**文章发布时间**（本地时区展示）；无日期的条目回退抓取时间。
- **七维筛选矩阵**：时间窗、**地区**（欧洲/北美/东亚/南亚/中东与北非/非洲/拉美/大洋洲/国际组织）、板块、内容形态（快讯报道 / 交易立项 / 书评评论 / 榜单奖项 / 预告物料）、主题、语言、信源；带当前窗口计数。筛选会同步到 URL（可深链分享）。
- **情报链折叠**：同一事件的相似标题在 14 天窗口内按标题词集合归并（相同标题、Jaccard ≥ 0.45、或共享 ≥3 词且 Jaccard ≥ 0.33、或子集且较短标题 ≥3 词），每条链默认只显示最新 1 条，可展开全部进展并看到所有来源。
- **搜索**：空格分词 AND 匹配标题、摘要、实体、主题、来源、中文译文；结果按相关度排序（默认）并可切回时间；带**搜索汇总面板**（命中数、独立信源、语种、时间跨度、相关主题/主体、多源情报链）。
- **热词雷达 / 主体追踪 / 主题热度**：近 7 天实体与主题提及次数，对比前 7 天给出增减；点击实体直接搜索。
- **关注词与收藏**：右侧添加关键词（写入 SQLite），卡片标记「关注命中」，可切「只看关注」；卡片可收藏、可切「只看收藏」；均持久化在本地库。
- **机器翻译**：顶栏「自动中译」开关（滚动到非中文卡片时只翻译标题，最多 2 并发，节流队列）；卡片「中译」按钮按需翻译标题+摘要，缓存到 SQLite + 浏览器 localStorage。提供链：Google gtx（短超时）→ MyMemory（按卡片语言传 `source`，避免误用英文对），实测英/西/德/法/日/意/韩→中文可用；**机器翻译仅作参考**。
- **复制摘要 / 导出 CSV**：CSV 按当前筛选导出（UTF-8 BOM）。
- 卡片显示 **语言标签 + 国家代码 + 地区提示**，方便一眼识别来源地。

### 国际消息（`/world.html`）
- **不带中国大陆信源**的独立国际版：顶部地区标签页（全部国际 + 10 个地区及各自计数）、时间窗（3 天 / 7 天 / 30 天 / 全部，默认 7 天）、站内搜索（`q` 仅搜国际源，带国际搜索汇总）、自动中译 / 手动中译、收藏 / 复制 / 展开情报链 / 加载更多。
- **右侧看板**：地区分布条形图（可点击切地区）、当前地区的活跃国际信源排行（点击按信源名搜索）、近 7 天国际高频主体（点击搜索）。
- 每条卡片带 **地区 pill + 国家代码**；主题芯片跳回首页对应主题；实体芯片在当前国际范围内搜索；筛选/时间/搜索同步到 URL。
- 东南亚标签：暂无稳定一手 RSS 源，显示明确空状态与说明（不是静默空白）。
- 移动端（390×844）完整适配，无横向溢出。

### 每日简报（`/briefing.html`）
- 默认 3 天窗口（24h / 3d / 7d）；按四大板块给出每板块 8 条精选（优先多源链、关注命中、来源分散，同一来源最多 2 条），附高频主体与统计；打印样式为白底 A4 双栏，**「打印 / 存为 PDF」** 直接走浏览器打印。
- 样例 PDF：`docs/screenshots/briefing-sample.pdf`。

### 信源看板（`/sources.html`）
- 全部信源列表：板块/条线、语言·地区、近 7 天条数、累计入库、最近成功时间、状态（正常 / 告警·重试中 / 失败 / 待抓取 / 已停用）与错误原文；顶部 KPI 与「立即同步全部」按钮。

### 数据口径
- 摘要只来自 RSS/Atom 的标题与摘要（或网页列表标题），**不抓全文、不再分发全文**；分类、实体、聚类、地区映射均为确定性规则，可复现。
- 地区按信源 `country` 经 `config/regions.json` 映射；`MENA`（ArabLit，跨中东北非）归入中东与北非；`INTL`（WIPO 等）归入国际组织；未知代码回退国际组织。文章入库时写入 `region` 字段（旧库自动补列 + 回填）。

---

## 4. API

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 版本、文章数、启用信源数、是否禁抓取 |
| GET | `/api/meta` | 板块、主题、内容形态、语言、**地区注册表**、实体类型、page_size |
| GET | `/api/status` | 后台同步状态（running/processed/total/最近一次摘要） |
| POST | `/api/refresh` | 触发后台全量同步（45 秒内刚抓过的手动跳过；`PUB_NO_FETCH` 下返回 `fetch_disabled`） |
| GET | `/api/stats?hours=72` | 当前窗口收录/链/活跃源/关注命中；`hours=0` 为全部时间 |
| GET | `/api/facets?hours=72&intl=1&region=europe` | 时间窗内板块/主题/语言/形态/**地区**/信源计数；支持 `intl`、`region` |
| GET | `/api/articles` | 参数：`hours, desk, topic, type, lang, source, region, intl, q, watch, saved, include_filtered, sort=time|relevance, limit, offset` |
| GET | `/api/chains` | 同上参数；返回按情报链折叠后的 `chains`（含全部 `members`）；有 `q` 时附 `summary` 搜索汇总 |
| GET | `/api/article?id=` | 单条详情 + 同链条目（含 `region`/`region_label`） |
| GET | `/api/trends?hours=168&intl=1&region=` | 近 N 天实体与主题计数及相对上一周期增量；支持 `intl`、`region` |
| GET | `/api/briefing?hours=72` | 简报数据（四板块精选、统计、高频主体） |
| GET | `/api/sources` | 信源健康明细与汇总 |
| GET | `/api/export.csv` | 按筛选导出 CSV（最多 5000 条；支持 `region`/`intl`） |
| GET/POST/DELETE | `/api/watchlist` | 关注词列表 / 添加 `{term}` / 删除 `?term=` |
| POST/DELETE | `/api/save` | 收藏 `{id}` / 取消 `?id=` |
| POST | `/api/translate` | `{text, target?, source?}` → `{translated, provider, cached}` |

所有 API 返回 JSON（UTF-8，`Cache-Control: no-store`）；静态页带严格 CSP（只允许同源脚本/样式，无外链字体或 CDN）。静态路由：`/`、`/world.html`、`/briefing.html`、`/sources.html`。

---

## 5. 架构与目录

```text
<WORKSPACE>\agentworkplace3\bookscreen-intel\
├─ run.bat / start.vbs            前台运行 / 无窗口后台启动
├─ config\
│  ├─ settings.json               端口 8792、代理 127.0.0.1:7897、抓取间隔、UA、翻译
│  ├─ feeds.json                  125 个信源（117 启用 RSS/Atom + 4 网页列表，4 停用）
│  ├─ lexicon.json                4 板块、17 主题（1616 关键词）、5 内容形态、停用词
│  ├─ entities.json               279 个实体 + 类型 + 别名
│  └─ regions.json                10 个地区 + 国家代码 → 地区映射（含 MENA / INTL）
├─ server\
│  ├─ app.py                      标准库 HTTP 服务 + JSON API + 静态页
│  ├─ ingest.py                   RSS/Atom/HTML 抓取、规范化、调度、退避
│  ├─ classify.py                 主题/板块/内容形态/实体（确定性规则，门控，多语种词表）
│  ├─ cluster.py                  标题词集合并查集聚类（14 天，单簇≤12）
│  ├─ db.py                       SQLite WAL、地区迁移与筛选/搜索/链/报表/关注/收藏
│  ├─ regions.py                  地区读取/映射
│  ├─ textutil.py                 日期/HTML/URL 规范化、分词
│  └─ translate.py                Google → MyMemory + SQLite 缓存（按源语言）
├─ web\
│  ├─ index.html / app.js         情报流（含地区筛选）
│  ├─ world.html / world.js       国际消息（GLOBAL EDITION）
│  ├─ briefing.html / briefing.js  每日简报（打印样式）
│  ├─ sources.html / sources.js    信源看板
│  ├─ common.js / styles.css / favicon.svg
├─ data\
│  ├─ pubintel.db                 SQLite 主库（WAL）
│  └─ server.log                  运行日志
├─ tests\test_core.py             24 项单测 + HTTP 集成测试（不联网）
├─ tools\                         探测（probe_feeds/probe_intl/probe_intl2/probe_sea）、词表补丁、重分类、清理、UI 验收
└─ docs\
   ├─ ui-check.json               首页/简报/信源真实 Chrome 验收（26 项）
   ├─ ui-check-world.json         国际消息真实 Chrome 验收（18 项）
   └─ screenshots\*.png + briefing-sample.pdf
```

**数据表**：`feeds`、`articles`（含 `region` 列；旧库启动时自动 `ALTER TABLE` 补列并回填）、`translations`、`watched_terms`、`saved_articles`、`meta`、`ingest_runs`。

**分类逻辑**：
- 每个主题按关键词在标题（×3）与摘要（×1）中命中打分；板块分 = 信源板块先验（3.2）+ 该板块主题得分加权之和；**非中文信源不应用中文关键词**（避免日文汉字误中「新作」等词）。词表含西/法/德/意/俄语关键词，英语关键词同样用于英文国际源。
- 宽口径信源标记 `gate`：只有命中**本板块**主题集且板块判定仍属本板块才保留，其余置 `filtered=1` 软隐藏（可 `include_filtered=1` 查看）。国际新增 gate 源：El País/ABC/ANSA/la Repubblica/El Tiempo/Afrocritik/Kommersant/CBC Books（books）、Soompi/The Hindu Entertainment（screen）。
- 内容形态按关键词命中打分取最高（`deal` / `review` / `list` / `preview` / 默认 `news`）。

---

## 6. 配置与扩展

### 加一个 RSS/Atom 源
1. 先用 `tools/probe_intl.py` 等方式确认 URL 可访问、条数 >0、日期新鲜且非空；
2. 在 `config/feeds.json` 的 `feeds` 追加：
```json
{
  "id": "example-feed", "name": "显示名", "publisher": "机构名", "desk": "books",
  "language": "es", "country": "ES", "beat": "条线", "kind": "rss", "proxy": true,
  "url": "https://example.com/feed/", "homepage": "https://example.com/",
  "refresh_minutes": 60, "max_items": 20, "enabled": true
}
```
   `desk` ∈ `publishing | books | screen | dtp`；`country` 用 ISO-2，由 `config/regions.json` 映射地区（跨区/特殊可用 `MENA`、`INTL`，或在 feed 上加 `"region": "europe"` 覆盖）。境外站点一般 `proxy:true`（走 `settings.proxy`，可用 `PUB_PROXY` 覆盖）；国内及个别直连更稳的境外站（如 `lefigaro-livres`）设 `proxy:false`。可选 `"gate": true`、`"exclude_title": "正则"`。
3. 重启服务或等下一轮巡检；也可以在 Python 里 `ingest.run_cycle(force=True, only_feeds=["example-feed"])` 单测该源。

### 加一个 HTML 列表源（无 RSS）
`kind: "html"` 需要的字段：`url`（列表页）、`item_regex`（带 `url_group`/`title_group`，可选 `date_group` 或 `date_from_url` 正则）、可选 `title_extract_regex`、`detail_scan`、`detail_date_regex`、`detail_summary_regex`、`max_age_days`、`require_date`。参考 `cbbr`、`chinaxwcb`、`nppa-news`、`nppa-notice`。

### 改词表 / 实体 / 地区映射之后
```text
C:\py\python.exe tools\reclassify.py         # 重新分类 + 重算地区 + 重算情报链
C:\py\python.exe tools\cleanup_db.py         # 应用 exclude_title、清理停用源与坏翻译缓存
```
- 词表补丁脚本：`tools\patch_lexicon.py`（多语种基础补丁）、`tools\patch_lexicon_intl.py`（意大利语/俄语/韩剧 drama 关键词）、`tools\add_intl_feeds.py`（国际源清单，幂等）。
- 新增/调整地区映射：修改 `config/regions.json` 后运行 `reclassify.py` 重算文章 `region`（`feed.region` 优先于 country 映射）。

### 环境变量
`PORT`（默认 8792）、`HOST`（默认 127.0.0.1）、`PUB_DB`（SQLite 路径）、`PUB_NO_FETCH=1`（离线只读：不启动调度，刷新返回 `fetch_disabled`）、`PUB_PROXY`（覆盖 settings 代理）。

---

## 7. 验证记录（2026-12-20）

| 项目 | 结果 |
|---|---|
| 单元 + HTTP 集成测试 `tests\test_core.py` | **24 / 24 PASS**（新增：`/api/meta` 地区注册表、`intl`/`region` 文章/链/facets/trends/CSV 过滤、`world.html`/`world.js` 静态页） |
| 首页/简报/信源 Chrome UI 验收 `tools\ui_check.py` | **26 / 26 PASS**（新增地区筛选：欧洲 → 116 链 / 121 条，chip「地区：欧洲」）；console 0、page errors 0、failed requests 0；PDF 约 596 KB；信源表 **113 行** |
| 国际消息 Chrome UI 验收 `tools\ui_check_world.py` | **18 / 18 PASS**：默认 20 卡、11 个地区标签、10 个地区+全部国际、地区切换（欧洲/南亚/东南亚空态/拉美）、搜索汇总、时间窗、手动中译、收藏/取消、加载更多 20→40、390×844 无横向溢出、0 console/page error、0 failed request |
| 首轮全量（04:27–04:28 UTC） | 91 源：90 成功 / 1 失败（`printmag 403`）；入库 1,193 后清理为 1,191 |
| 国际源批次（04:44–04:47 UTC） | 21 新源首轮 20 成功 / 1 失败（`lefigaro-livres` 代理 SSL）；改 `proxy:false` 后成功入库 15 条；共新增 306 条；`hani-culture` 因无发布时间停用并清退 15 条；清理后库内 **1,482 条**（`filtered=1` 216，可见 1,266） |
| 当前数据（12:47 本地） | 24h 176 条 / 42 源；3 天 606 条 / 576 链 / 80 源；7 天 811 条 / 92 源；国际 7 天 779 条 / 89 源（北美 455、欧洲 169、东亚 44、大洋洲 36、南亚 29、拉美 28、非洲 13、中东与北非 5；东南亚 0）；语言 3 天：en 456、fr 45、es 37、ja 25、zh 24、de 7、it 5、ru 4、pl 2、zh-Hant 1 |
| 信源健康 | 113 配置 / 111 启用（107 RSS + 4 HTML）/ 110 成功 / 1 失败（`printmag http-403`）/ 2 停用（`folha-ilustrada`、`hani-culture`） |
| 翻译接口 | Google 当前 429 时转 MyMemory（约 2.6–3.3 秒）：英/西/德/法/日均可；国际页手测韩剧标题 → “观看：韩孝珠和孔明在“On Your Ground”预告片中获得初恋的第二次机会” |
| 数据与截图 | `data\pubintel.db`、`docs\ui-check.json`、`docs\ui-check-world.json`、`docs\screenshots\world-*.png` 等 |

**未闭合 / 已知边界**
- 仅抓 RSS/网页列表的标题与摘要，不抓全文；聚合站只显示摘要，版权归原发布方，点击跳原文。
- 情报链只按**同语种标题词集合**归并；跨语言同事件不会合并；可能把同刊多篇书单或栏目结构相似文章并在一起，展开可见成员自行判断。
- 分类/实体是关键词规则，不是语义模型：非拉丁语种（韩、俄、波兰语等）只对已覆盖词表有效；部分文化版块文章可能跨板块或被 `filtered` 隐藏。
- **国际覆盖不均**：北美（尤其美国）仍占国际消息约 58%；欧洲、东亚、南亚、拉美、非洲、大洋洲已有稳定源；**东南亚暂无稳定一手 RSS 源**（候选多为综合生活/娱乐或失效），中东与北非目前仅 ArabLit（7 天 5 条），国际组织仅 WIPO（更新慢，7 天内 0 条）。这是数据源可得性问题，已在 `/world.html` 明确展示空状态。
- 翻译为机器翻译（Google 限流时 MyMemory），非中文长标题/摘要可能出现直译腔，已标注「机器翻译 · 仅作参考」。
- `printmag` 目前 403（WAF 限流，探测时曾成功）；`cbbr` 站点更新停在 2026-09 左右；`tvseriesfinale` RSS 最新条目停在 2026-10；`rumpus` 首轮 403 后恢复；`lefigaro-livres` 需直连（`proxy:false`）。

---

## 8. 运维、备份与回退

- **当前进程**：`C:\py\pythonw.exe -X utf8 <WORKSPACE>\agentworkplace3\bookscreen-intel\server\app.py`，监听 `127.0.0.1:8792`（已登记到 `<WORKSPACE>\agentworkplace1\docs\端口注册表.md`）；日志 `data\server.log`。
- **停止**：`Get-NetTCPConnection -LocalPort 8792` 找到 PID 后，确认命令行属于 `bookscreen-intel` 再 `Stop-Process`。
- **备份 DB**：停服后复制 `data\pubintel.db`（含 `-wal/-shm` 时一并复制，或先执行 `PRAGMA wal_checkpoint(TRUNCATE)`）。
- **重建索引**：删除 `data\pubintel.db*` 后重启或运行 `tools\run_once.py`（约 40–70 秒，受网络影响；旧库会自动迁移 `region` 列）。
- **回归验收**：`C:\py\python.exe tests\test_core.py`；服务启动后 `C:\py\python.exe tools\ui_check.py` 与 `tools\ui_check_world.py`（真实 Chrome，会写 `docs\ui-check*.json` 和截图；主测试会临时加/删关注词 `Netflix`，国际测试会临时收藏/取消）。
- **本轮改动的共享文件备份**：
  - 首版：`<WORKSPACE>\brain\facts.md.bak-20261220-bookscreen-intel`、`<WORKSPACE>\brain\decisions.md.bak-20261220-bookscreen-intel`、`<WORKSPACE>\agentworkplace1\docs\端口注册表.md.bak-20261220-bookscreen-intel`
  - 国际扩展轮：`<WORKSPACE>\brain\facts.md.bak-20261220-intl`、`<WORKSPACE>\brain\decisions.md.bak-20261220-intl`、`<WORKSPACE>\agentworkplace1\docs\端口注册表.md.bak-20261220-intl`、`<WORKSPACE>\brain\briefs\20261220-出版物情报站-交付.md.bak-20261220-intl`
  - 项目内本轮文件备份后缀 `.bak-20261220-intl`（`config/feeds.json`、`config/lexicon.json`、`server/db.py`、`server/app.py`、`server/ingest.py`、`web/index.html`、`web/app.js`、`web/styles.css`、`tests/test_core.py`）。
- **回退**：整体回退——停止 8792 的 `app.py` 进程并删除 `<WORKSPACE>\agentworkplace3\bookscreen-intel\`；仅回退国际扩展——用 `.bak-20261220-intl` 恢复项目文件并用首版 DB 备份恢复 `data\pubintel.db`（或者删除 DB 重建）；共享文档用对应 `.bak` 覆盖恢复。
