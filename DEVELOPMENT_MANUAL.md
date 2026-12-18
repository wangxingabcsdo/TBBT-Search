# TBBT 台词搜索系统 — 开发行动手册

> 技术栈：FastAPI + SQLite + 双语独立 `.srt` 字幕 + FFmpeg
> 目标：先跑通“数据 → 搜索 → 片段”主链路，再叠加体验与分享功能。

---

## 一、项目结构

```
tbbt-quote-search/
├── backend/                 # FastAPI 后端
│   ├── main.py              # 应用入口
│   ├── config.py            # 配置（Pydantic Settings）
│   ├── database.py          # 数据库连接与 Session
│   ├── models.py            # SQLAlchemy 数据模型
│   ├── schemas.py           # Pydantic 返回模型
│   ├── crud.py              # 数据库操作封装
│   ├── routers/             # API 路由
│   │   ├── search.py
│   │   ├── clips.py
│   │   └── share.py
│   └── scripts/             # 一次性脚本
│       ├── init_db.py       # 初始化数据库
│       └── import_subtitles.py  # 导入字幕
├── frontend/                # 简单前端页面
│   └── index.html
├── data/
│   ├── subtitles/           # 英文字幕 + 中文字幕（成对放置）
│   ├── videos/              # 完整剧集视频文件
│   └── clips/               # 自动生成的片段缓存
├── tests/                   # pytest 测试
├── .env                     # 本地环境变量（从 .env.example 复制）
├── .env.example
├── requirements.txt
└── DEVELOPMENT_MANUAL.md    # 本手册
```

---

## 二、环境准备

1. 进入项目目录：
   ```bash
   cd tbbt-quote-search
   ```

2. 创建并激活虚拟环境：
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # Windows: .venv\Scripts\activate
   ```

3. 安装依赖：
   ```bash
   pip install -r requirements.txt
   ```

4. 复制环境变量模板并修改：
   ```bash
   cp .env.example .env
   ```

5. 确认 FFmpeg 已安装：
   ```bash
   ffmpeg -version
   ```

---

## 三、数据文件放置规范

### 字幕文件

双语字幕分开存放，文件名需一一对应：

```
data/subtitles/
├── S01E01.en.srt      # 英文字幕
├── S01E01.zh.srt      # 中文字幕
├── S01E02.en.srt
└── S01E02.zh.srt
```

命名规则：`S{季数}E{集数}.{语言}.srt`，例如 `S01E01.en.srt`。

### 视频文件

```
data/videos/
├── S01E01.mkv
└── S01E02.mkv
```

命名规则：`S{季数}E{集数}.{扩展名}`，例如 `S01E01.mkv`。

---

## 四、开发任务清单

### 任务 1：项目骨架 ✅

- [x] 创建目录结构
- [x] 创建 `requirements.txt`
- [x] 创建 `.env.example`
- [x] 创建 `backend/config.py`
- [x] 创建 `backend/main.py`（含 `/health`）
- [x] 创建本开发手册

**验证命令**：
```bash
uvicorn backend.main:app --reload
# 浏览器访问 http://127.0.0.1:8000/health
```

---

### 任务 2：数据库模型与初始化

**目标**：定义 `episodes` 和 `subtitles` 表。

**待创建文件**：
- `backend/database.py`
- `backend/models.py`
- `backend/schemas.py`
- `backend/scripts/init_db.py`

**数据表结构**：

```sql
episodes
- id: INTEGER PRIMARY KEY
- season: INTEGER NOT NULL
- episode: INTEGER NOT NULL
- title: TEXT
- video_path: TEXT

subtitles
- id: INTEGER PRIMARY KEY
- episode_id: INTEGER FOREIGN KEY
- start_time: REAL NOT NULL   -- 秒
- end_time: REAL NOT NULL
- en_text: TEXT
- zh_text: TEXT
```

**验证命令**：
```bash
python backend/scripts/init_db.py
# 检查 data/app.db 是否生成
```

---

### 任务 3：字幕解析与导入

**目标**：将成对的 `.en.srt` 和 `.zh.srt` 解析并导入数据库。

**待创建文件**：
- `backend/scripts/import_subtitles.py`

**核心逻辑**：
1. 扫描 `data/subtitles/`。
2. 解析 `.en.srt`，按时间戳建立 `start_time` → 英文文本映射。
3. 解析 `.zh.srt`，按时间戳建立 `start_time` → 中文文本映射。
4. 合并两条字幕流：以英文时间戳为基准，匹配最近的中文行。
5. 根据文件名推断 `season` 和 `episode`，写入 `episodes` 表。
6. 写入 `subtitles` 表。

**验证命令**：
```bash
python backend/scripts/import_subtitles.py
# 观察导入统计
```

---

### 任务 4：双语全文搜索 API

**目标**：实现 `GET /api/search`。

**待创建文件**：
- `backend/routers/search.py`
- 更新 `backend/main.py` 注册路由

**接口定义**：

```
GET /api/search?q={keyword}&lang=both&season=&episode=&page=1&page_size=20
```

参数：
- `q`: 搜索关键词
- `lang`: `en` | `zh` | `both`
- `season`: 可选，过滤季
- `episode`: 可选，过滤集
- `page`: 页码，默认 1
- `page_size`: 每页数量，默认 20

返回：
```json
{
  "total": 100,
  "page": 1,
  "page_size": 20,
  "results": [
    {
      "id": 1,
      "season": 1,
      "episode": 1,
      "start_time": 12.5,
      "end_time": 15.2,
      "en_text": "...",
      "zh_text": "...",
      "matched_text": "...",
      "matched_lang": "en"
    }
  ]
}
```

**实现策略（SQLite 阶段）**：
- 使用 `LIKE '%keyword%'` 做模糊搜索。
- `lang=both` 时同时查 `en_text` 和 `zh_text`，用 `UNION` 或两次查询合并。

**验证命令**：
```bash
curl "http://127.0.0.1:8000/api/search?q=hello&lang=en"
```

---

### 任务 5：FFmpeg 片段生成与缓存

**目标**：根据字幕时间戳切出视频片段。

**待创建文件**：
- `backend/routers/clips.py`
- 更新 `backend/main.py` 注册路由

**接口定义**：

```
POST /api/clips
Body: { "subtitle_id": 1, "padding_before": 2.0, "padding_after": 2.0 }

GET /api/clips/{clip_id}
```

**核心逻辑**：
1. 根据 `subtitle_id` 查 `start_time`、`end_time`、`episode_id`。
2. 根据 `episode_id` 查 `video_path`。
3. 计算起止时间：`start = start_time - padding_before`，`end = end_time + padding_after`。
4. 生成缓存文件名：`data/clips/S01E01_10.50_15.20.mp4`。
5. 文件已存在直接返回，否则调用 FFmpeg 生成。
6. `GET /api/clips/{clip_id}` 使用 `FileResponse` 返回。

**验证命令**：
```bash
curl -X POST "http://127.0.0.1:8000/api/clips" \
  -H "Content-Type: application/json" \
  -d '{"subtitle_id": 1}'
```

---

### 任务 6：前端搜索与播放页面

**目标**：做一个单页面，支持搜索、展示双语结果、播放片段。

**待创建文件**：
- `frontend/index.html`
- 可选：`frontend/app.js`、`frontend/style.css`

**页面功能**：
1. 搜索框 + 搜索按钮。
2. 结果卡片：显示季集、时间戳、双语台词、高亮命中词。
3. “播放片段”按钮：内嵌 `<video>` 播放 `/api/clips/{id}`。
4. “分享”按钮：复制短链接。

**验证方式**：浏览器打开 `frontend/index.html`，输入关键词测试。

---

### 任务 7：分享短链接

**目标**：生成可分享的短链接。

**待创建文件**：
- `backend/routers/share.py`
- 更新 `backend/main.py` 注册路由

**数据表结构**：

```sql
share_links
- id: INTEGER PRIMARY KEY
- short_code: TEXT UNIQUE
- subtitle_id: INTEGER FOREIGN KEY
- context: TEXT  -- JSON 字符串
- created_at: TIMESTAMP
```

**接口定义**：

```
POST /api/share
Body: { "subtitle_id": 1, "context": { "padding_before": 2, "padding_after": 2 } }

GET /api/s/{short_code}
```

**短码生成**：8 位大小写字母 + 数字。

---

### 任务 8：测试与优化

**目标**：补测试、修边界、做性能优化。

**待创建文件**：
- `tests/test_health.py`
- `tests/test_search.py`
- `tests/test_clips.py`
- `tests/test_share.py`

**边界情况**：
- 视频文件不存在
- FFmpeg 未安装
- 搜索结果为空
- 台词时间戳越界
- 字幕文件编码不是 UTF-8

**优化方向**：
- 搜索从 `LIKE` 迁移到 SQLite FTS5
- 片段生成改为异步（若后续数据量大）
- 添加请求日志

---

## 五、常用命令速查

```bash
# 启动后端
uvicorn backend.main:app --reload

# 初始化数据库
python backend/scripts/init_db.py

# 导入字幕
python backend/scripts/import_subtitles.py

# 运行测试
pytest

# 生成片段（示例）
curl -X POST "http://127.0.0.1:8000/api/clips" \
  -H "Content-Type: application/json" \
  -d '{"subtitle_id": 1}'
```

---

## 六、注意事项

1. **版权问题**：本项目仅用于个人学习，请勿公开传播完整视频片段。
2. **字幕对齐**：独立 `.srt` 文件可能时间戳不完全一致，导入时需要做最近时间匹配。
3. **视频路径**：`video_path` 建议存相对路径，方便迁移。
4. **缓存策略**：片段首次生成较慢，后续直接从 `data/clips/` 读取。
