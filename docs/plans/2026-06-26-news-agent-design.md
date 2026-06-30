# 热点新闻写作 Agent 设计说明

## 背景与目标

开发一个 AI agent，可以自动抓取多平台新闻热点，由用户筛选主题后生成文章，审核通过后发布到微信公众号。

### 工作流程

```
抓取热点 → 用户筛选主题 → AI 生成文章 → 用户审核 → 发布到公众号
```

### 成功标准

- 支持多个新闻源的热点抓取（知乎热榜、36氪、掘金、RSS）
- 支持三种 LLM 切换（Claude / OpenAI / DeepSeek）
- 用户可在 CLI 或 Web 界面中筛选热点、审核文章
- 文章可发布到微信公众号（草稿箱/发布）
- 支持自定义 RSS 新闻源

## 现状与约束

- 从零开始，项目目录为空
- 新闻源均无官方开放 API，需通过前端内部接口或页面抓取获取数据
- 一人开发维护，技术栈应简洁
- 运行环境为 Windows 10

## 方案对比

本项目仅有一种选型方案（经讨论确认），对比点在于技术选型内部的选项。

### 方案一：纯 Python 技术栈（选定）

| 层 | 技术选择 |
|---|---|
| 核心库 | Python 3.11+ |
| CLI | Click + Rich |
| Web | FastAPI + Jinja2 + Alpine.js |
| 数据库 | SQLite（内置） |
| LLM 调用 | openai 库（兼容 OpenAI / DeepSeek）+ anthropic 库 |
| 新闻抓取 | httpx + BeautifulSoup + Playwright |
| 公众号发布 | 微信官方 API（httpx 直接调用） |
| 项目管理 | pip + venv + requirements.txt |

### 被排除的技术

| 技术 | 排除原因 |
|---|---|
| LangGraph | 工作流为线性管道（抓→选→写→审→发），不需要复杂 Agent 编排 |
| Embedding / 向量数据库 | MVP 阶段不需要语义去重和检索，后续可加 |
| Node.js / Go | 爬虫生态不如 Python |
| Vue 3 + Vite | 对单人项目来说前端工具链过重 |
| ChromaDB / Milvus | 超出当前需要 |

## 详细设计

### 架构概览

```
┌──────────────────────────────────────────────────┐
│                  用户交互层                        │
│      CLI (Click+Rich)     Web (FastAPI)           │
└──────────────────────┬───────────────────────────┘
                       │
┌──────────────────────▼───────────────────────────┐
│                  核心业务层                        │
│  ┌──────────┐  ┌──────────┐  ┌────────────────┐  │
│  │ 新闻源抓取│  │ 文章生成 │  │ 公众号发布     │  │
│  │ - 知乎    │  │ - Claude │  │ - 草稿         │  │
│  │ - 36氪   │  │ - OpenAI │  │ - 发布         │  │
│  │ - 掘金   │  │ - DeepSeek│ │                │  │
│  │ - RSS    │  │         │  │                │  │
│  └──────────┘  └──────────┘  └────────────────┘  │
└──────────────────────┬───────────────────────────┘
                       │
┌──────────────────────▼───────────────────────────┐
│                  数据层                            │
│                    SQLite                          │
│     - 热点记录  - 文章存档  - 配置存储              │
└──────────────────────────────────────────────────┘
```

### 模块划分

#### 1. 新闻源抓取模块 `newsagent/sources/`

每个数据源实现为独立插件，继承统一基类：

```
newsagent/sources/
├── base.py          # BaseSource 抽象类
├── zhihu.py         # 知乎热榜
├── kr36.py          # 36氪热点
├── juejin.py        # 掘金热门
├── rss.py           # RSS 订阅源
└── manager.py       # 源管理器（调度所有源）
```

**BaseSource 接口：**

```python
class BaseSource(ABC):
    name: str          # 来源名称
    enabled: bool

    @abstractmethod
    async def fetch(self) -> List[RawItem]:
        """抓取该源的热点列表，返回统一数据结构"""
        pass
```

**统一数据模型 `RawItem`：**

```python
@dataclass
class RawItem:
    title: str
    url: str
    summary: str
    hot_score: int | None    # 热度值（可能为空）
    source: str              # 来源标识
    published_at: datetime | None
```

**抓取方式（各源）：**

| 来源 | 接口/URL | 方法 |
|---|---|---|
| 知乎热榜 | `zhihu.com/api/v3/feed/topstory/hot-lists` | JSON 解析 |
| 36氪 | 36kr.com 前端内部接口 | JSON 解析 |
| 掘金 | api.juejin.cn 热门推荐接口 | JSON 解析 |
| RSS | 用户配置的 feed URL | feedparser XML 解析 |

**去重合并：**
- 各源抓取完成后，由 `manager.py` 统一去重
- 按标题关键词相似度（分词 + Jaccard 相似度）合并同事件热点
- 合并后记录 `merged_from` 字段保留来源标签

#### 2. 文章生成模块 `newsagent/writer/`

```
newsagent/writer/
├── base.py          # LLMClient 抽象类
├── claude.py        # Claude API
├── openai.py        # OpenAI API
├── deepseek.py      # DeepSeek API
├── styles.py        # 写作风格预设
└── prompts.py       # Prompt 模板
```

**LLM 适配器接口：**

```python
class LLMClient(ABC):
    @abstractmethod
    async def generate_article(
        self,
        topic: str,
        context: str,
        style: str,
        user_notes: str = ""
    ) -> str:
        """根据热点生成文章"""
        pass
```

**写作风格预设 `styles.py`：**

| 风格 | 说明 |
|---|---|
| `深度分析` | 3000 字，数据驱动，逻辑严密 |
| `轻松解读` | 1500 字，通俗易懂，适合公众号 |
| `快讯短评` | 500 字，快速点评 |
| `自定义` | 用户自由输入风格描述 |

#### 3. 公众号发布模块 `newsagent/publisher/`

```
newsagent/publisher/
├── wechat.py        # 微信 API 封装
└── templates.py     # 文章转公众号格式
```

**功能：**
- `create_draft(title, content)` — 将 Markdown 文章转为微信富文本并创建草稿
- `submit_publish(draft_id)` — 提交草稿发布（需微信扫码确认）
- `check_status(draft_id)` — 查询发布状态

**依赖微信 API：**
- 获取 AccessToken: `POST /cgi-bin/token`
- 创建草稿: `POST /cgi-bin/draft/add`
- 提交发布: `POST /cgi-bin/freepublish/submit`
- 素材上传: `POST /cgi-bin/material/add_news`

**配置项（存在 SQLite 的 config 表中）：**
```json
{
  "wechat_appid": "xxx",
  "wechat_appsecret": "xxx",
  "wechat_token_expires_at": 0,
  "wechat_access_token": ""
}
```

#### 4. 数据模型与存储 `newsagent/models/`

**SQLite 表结构：**

```sql
-- 新闻源配置
CREATE TABLE sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,         -- 例如 "zhihu", "kr36"
    type TEXT NOT NULL,         -- "builtin" | "rss" | "custom"
    config TEXT,                -- JSON 格式的配置（RSS URL 等）
    enabled BOOLEAN DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 热点记录
CREATE TABLE hot_topics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    url TEXT,
    summary TEXT,
    hot_score INTEGER,
    source TEXT NOT NULL,       -- 主来源
    merged_from TEXT,           -- JSON 数组，合并的子来源
    fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_read BOOLEAN DEFAULT 0  -- 用户是否已查看
);

-- 文章
CREATE TABLE articles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_id INTEGER REFERENCES hot_topics(id),
    title TEXT NOT NULL,
    content TEXT NOT NULL,      -- Markdown
    style TEXT,                 -- 使用的风格
    llm_model TEXT,             -- 使用的模型
    status TEXT DEFAULT 'draft', -- draft | reviewed | publishing | published
    wechat_draft_id TEXT,       -- 微信草稿 ID
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMP
);
```

#### 5. CLI 交互模块 `newsagent/cli/`

```python
pip install click rich
```

**命令设计：**

| 命令 | 功能 |
|---|---|
| `newsagent hot` | 查看热点列表，选择主题 |
| `newsagent write <topic_id>` | 为指定主题生成文章 |
| `newsagent list` | 查看已有文章列表及状态 |
| `newsagent edit <article_id>` | 编辑文章（打开文本编辑器） |
| `newsagent preview <article_id>` | 预览渲染后的文章 |
| `newsagent publish <article_id>` | 发布到公众号 |
| `newsagent config` | 查看/修改配置（LLM 选型、公众号等） |
| `newsagent sources` | 管理新闻源（启用/禁用/添加 RSS） |

**交互流程（`newsagent hot`）：**

```
$ newsagent hot
━━━ 今日热点（知乎·36氪·掘金）━━━━━━━━━━━━━━━
  #1  🔥 [36氪] 英伟达市值突破X万亿美元
  #2  📈 [知乎] OpenAI GPT-5 发布
  #3  💻 [掘金] React 19 正式发布
  ...
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
选择主题编号 (Enter=刷新, q=退出): 2

━━━ 写文章 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
风格: [1]深度分析  [2]轻松解读  [3]快讯短评
补充要点: 重点讨论对AI行业的影响
━━━ 生成中... ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

━━━ 草稿完成 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📄 OpenAI GPT-5 发布，AI 竞争进入新阶段
[1] 编辑  [2] 重新生成  [3] 预览  [4] 发布
操作: 
```

#### 6. Web 模块 `newsagent/web/`

**基于 FastAPI + Jinja2 + Alpine.js**

页面结构：

| 路由 | 页面 | 功能 |
|---|---|---|
| `/` | 热点列表 | 展示聚合热点，点击选为主题 |
| `/write/{topic_id}` | 文章生成 | 选择风格、填要点、生成 |
| `/articles` | 文章管理 | 所有文章列表及状态 |
| `/articles/{id}` | 文章编辑 | Markdown 编辑器、预览 |
| `/articles/{id}/preview` | 文章预览 | 渲染后预览（模拟公众号样式） |
| `/settings` | 配置页 | API Key、公众号配置 |
| `/sources` | 源管理 | 启停新闻源、添加 RSS |

**Web 交互方式：**

不需要单独的前端构建步骤。FastAPI + Jinja2 做模板渲染，Alpine.js 做前端交互（如热点选择、编辑预览切换、发布确认弹窗）。

### 异常与边界处理

| 场景 | 处理方式 |
|---|---|
| 新闻源抓取失败 | 单独重试3次，失败则跳过该源，不影响其他源 |
| 所有源都失败 | 返回错误信息"暂无热点数据，请检查网络或新闻源配置" |
| LLM API 调用失败 | 重试2次，带指数退避。失败后提示用户切换模型或稍后重试 |
| 微信号码过期/未配置 | 发布时检测，提示用户重新配置公众号信息 |
| 微信 API 限频 | 自动管理 AccessToken 缓存，超出限制时排队等待 |
| SQLite 写入冲突 | 使用 WAL 模式处理并发写入 |
| Markdown 转微信富文本 | 不支持过于复杂的 Markdown 语法（如 Mermaid 图表），转义时降级处理 |

### 测试策略

| 层级 | 工具 | 内容 |
|---|---|---|
| 单元测试 | pytest | Data models、去重算法、API 适配器 |
| 集成测试 | pytest + httpx | 抓取模块（Mock 远程接口）、LLM 调用 |
| CLI 测试 | click.testing | 各命令参数和交互流程 |
| Web 测试 | fastapi.testclient | 各路由的 GET/POST 请求 |
| 手动测试 | Playwright | 公众号发布全流程（需要真实微信号） |

**Mock 策略：**
- 新闻抓取：录制远程 JSON 响应作为 fixture
- LLM 调用：Mock 返回预设文章内容
- 微信 API：Mock 返回成功响应

### 项目目录结构

```
newsagent/
├── .env                    # 环境变量（API Keys 等）
├── requirements.txt
├── README.md
├── newsagent/
│   ├── __init__.py
│   ├── main.py             # 入口（CLI 命令定义）
│   ├── config.py           # 配置管理
│   ├── database.py         # SQLite 操作
│   ├── sources/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── zhihu.py
│   │   ├── kr36.py
│   │   ├── juejin.py
│   │   ├── rss.py
│   │   └── manager.py
│   ├── writer/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── claude.py
│   │   ├── openai.py
│   │   ├── deepseek.py
│   │   ├── styles.py
│   │   └── prompts.py
│   ├── publisher/
│   │   ├── __init__.py
│   │   ├── wechat.py
│   │   └── templates.py
│   ├── models/
│   │   ├── __init__.py
│   │   └── schema.py       # 数据模型定义
│   ├── cli/
│   │   ├── __init__.py
│   │   ├── hot.py           # hot 命令
│   │   ├── write.py         # write 命令
│   │   ├── articles.py      # list/edit/preview/publish 命令
│   │   └── config.py        # config/sources 命令
│   └── web/
│       ├── __init__.py
│       ├── app.py           # FastAPI 应用
│       ├── routes/          # 路由
│       ├── templates/       # Jinja2 模板
│       └── static/          # CSS/JS
├── tests/
│   ├── __init__.py
│   ├── test_sources.py
│   ├── test_writer.py
│   ├── test_publisher.py
│   └── test_models.py
└── docs/
    └── plans/
        └── 2026-06-26-news-agent-design.md
```

## 实施路线图

建议分四个阶段实现：

| 阶段 | 内容 | 预估 |
|---|---|---|
| **Phase 1** | 项目骨架 + 数据模型 + 新闻源抓取（知乎/36氪/掘金/RSS） | 3-4天 |
| **Phase 2** | LLM 适配器 + 文章生成 + CLI 交互 | 2-3天 |
| **Phase 3** | Web 界面（FastAPI + Jinja2 + Alpine.js） | 2-3天 |
| **Phase 4** | 公众号发布 + 测试 + 完善文档 | 2天 |

## 风险与待确认项

1. **36氪/掘金的数据接口稳定性** — 前端内部接口随时可能变更，需做好异常捕获和快速适配机制
2. **微信 API 权限** — 需要你提前在公众号后台开通开发者权限，获取 AppID/AppSecret
3. **API Key 管理** — LLM 的 API Key 存在 `.env` 文件中，注意不要提交到 Git
4. **IP 白名单** — 微信公众号 API 需要配置 IP 白名单，运行机器的 IP 需要加到公众号后台
