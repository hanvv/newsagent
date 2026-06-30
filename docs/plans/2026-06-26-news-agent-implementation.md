# 热点新闻写作 Agent 实施计划

> **给 Claude：** 按任务逐项执行本计划。每个任务先写测试、确认失败、实现、确认通过。

**目标：** 实现一个抓取热点 → 筛选主题 → AI 写文章 → 审核 → 发布公众号的完整 agent

**架构方案：** Python 核心库 + Click/Rich CLI + FastAPI/Jinja2 Web，模块化分层设计

**技术栈：** Python 3.11+, Click, Rich, FastAPI, Jinja2, Alpine.js, SQLite, httpx, BeautifulSoup

---

## 任务拆解

### Phase 1：项目骨架 + 数据模型 + 新闻源抓取

---

#### 任务 1.1：项目初始化与依赖配置

**涉及文件：**
- 新建：`D:\Desktop\newsagent\requirements.txt`
- 新建：`D:\Desktop\newsagent\.env.example`
- 新建：`D:\Desktop\newsagent\.gitignore`
- 新建：`D:\Desktop\newsagent\newsagent\__init__.py`

**步骤 1：创建项目根目录和包结构**

```bash
cd /d/Desktop/newsagent
mkdir -p newsagent/sources newsagent/writer newsagent/publisher newsagent/models newsagent/cli newsagent/web/routes newsagent/web/templates newsagent/web/static tests docs
```

**步骤 2：创建 requirements.txt**

```txt
# Core
click>=8.1.0
rich>=13.0.0
httpx>=0.27.0
beautifulsoup4>=4.12.0
lxml>=5.0.0
feedparser>=6.0.0
python-dotenv>=1.0.0
pydantic>=2.0.0
pydantic-settings>=2.0.0

# LLM
openai>=1.0.0
anthropic>=0.30.0

# Web
fastapi>=0.110.0
uvicorn>=0.27.0
jinja2>=3.1.0
python-multipart>=0.0.9
aiofiles>=23.0.0

# Markdown rendering
markdown>=3.5.0

# Testing
pytest>=8.0.0
pytest-asyncio>=0.23.0
httpx>=0.27.0
```

**步骤 3：创建 .env.example**

```env
# LLM API Keys
ANTHROPIC_API_KEY=sk-ant-...
OPENAI_API_KEY=sk-...
DEEPSEEK_API_KEY=sk-...

# Default LLM provider: claude | openai | deepseek
LLM_PROVIDER=claude

# WeChat Official Account
WECHAT_APPID=wx...
WECHAT_APPSECRET=...

# Web server
HOST=127.0.0.1
PORT=8000
```

**步骤 4：创建 .gitignore**

```gitignore
.env
__pycache__/
*.pyc
*.pyo
*.db
venv/
.env.local
```

**步骤 5：创建 newsagent/__init__.py**

```python
__version__ = "0.1.0"
```

**步骤 6：创建 tests/__init__.py**

空文件

**验证：**
```bash
cd /d/Desktop/newsagent
python -c "import newsagent; print(newsagent.__version__)"
```

---

#### 任务 1.2：数据模型与数据库层

**涉及文件：**
- 新建：`D:\Desktop\newsagent\newsagent\models\__init__.py`
- 新建：`D:\Desktop\newsagent\newsagent\models\schema.py`
- 新建：`D:\Desktop\newsagent\newsagent\database.py`
- 新建：`D:\Desktop\newsagent\tests\test_models.py`

**步骤 1：实现数据模型 `newsagent/models/schema.py`**

```python
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class SourceConfig(BaseModel):
    """新闻源配置"""
    id: Optional[int] = None
    name: str
    type: str = "builtin"  # builtin | rss | custom
    config: str = "{}"      # JSON string
    enabled: bool = True
    created_at: Optional[datetime] = None


class RawItem(BaseModel):
    """原始抓取的热点条目"""
    title: str
    url: str
    summary: str = ""
    hot_score: Optional[int] = None
    source: str
    published_at: Optional[datetime] = None


class HotTopic(BaseModel):
    """合并去重后的热点"""
    id: Optional[int] = None
    title: str
    url: str
    summary: str = ""
    hot_score: Optional[int] = None
    source: str
    merged_from: str = "[]"  # JSON array of source names
    fetched_at: Optional[datetime] = None
    is_read: bool = False


class Article(BaseModel):
    """生成的文章"""
    id: Optional[int] = None
    topic_id: Optional[int] = None
    title: str
    content: str
    style: str = ""
    llm_model: str = ""
    status: str = "draft"  # draft | reviewed | publishing | published
    wechat_draft_id: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    published_at: Optional[datetime] = None


class AppConfig(BaseModel):
    """应用配置（存数据库）"""
    key: str
    value: str
```

**步骤 2：实现数据库层 `newsagent/database.py`**

```python
import sqlite3
import json
import os
from datetime import datetime
from typing import Optional


DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "newsagent.db")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    """初始化数据库表"""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.executescript("""
        CREATE TABLE IF NOT EXISTS sources (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            type TEXT NOT NULL DEFAULT 'builtin',
            config TEXT DEFAULT '{}',
            enabled INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS hot_topics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            url TEXT DEFAULT '',
            summary TEXT DEFAULT '',
            hot_score INTEGER,
            source TEXT NOT NULL,
            merged_from TEXT DEFAULT '[]',
            fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_read INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS articles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic_id INTEGER REFERENCES hot_topics(id),
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            style TEXT DEFAULT '',
            llm_model TEXT DEFAULT '',
            status TEXT DEFAULT 'draft',
            wechat_draft_id TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            published_at TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS app_config (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
    """)

    # Seed default sources
    cursor.execute("SELECT COUNT(*) FROM sources")
    if cursor.fetchone()[0] == 0:
        default_sources = [
            ("zhihu", "builtin", "{}"),
            ("kr36", "builtin", "{}"),
            ("juejin", "builtin", "{}"),
        ]
        cursor.executemany(
            "INSERT INTO sources (name, type, config) VALUES (?, ?, ?)",
            default_sources,
        )

    conn.commit()
    conn.close()
```

Add CRUD functions for each table. Key functions:

```python
# --- Sources ---
def get_all_sources():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM sources ORDER BY id").fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_enabled_sources():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM sources WHERE enabled=1 ORDER BY id").fetchall()
    conn.close()
    return [dict(r) for r in rows]

def add_source(name: str, type: str, config: str = "{}"):
    conn = get_connection()
    cur = conn.execute("INSERT INTO sources (name, type, config) VALUES (?, ?, ?)",
                       (name, type, config))
    conn.commit()
    conn.close()
    return cur.lastrowid

def toggle_source(source_id: int, enabled: bool):
    conn = get_connection()
    conn.execute("UPDATE sources SET enabled=? WHERE id=?", (int(enabled), source_id))
    conn.commit()
    conn.close()

def delete_source(source_id: int):
    conn = get_connection()
    conn.execute("DELETE FROM sources WHERE id=?", (source_id,))
    conn.commit()
    conn.close()

# --- Hot Topics ---
def save_hot_topics(topics: list) -> int:
    """批量保存热点，返回保存数量"""
    conn = get_connection()
    count = 0
    for t in topics:
        conn.execute(
            """INSERT INTO hot_topics (title, url, summary, hot_score, source, merged_from)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (t.title, t.url, t.summary, t.hot_score, t.source, t.merged_from),
        )
        count += 1
    conn.commit()
    conn.close()
    return count

def get_hot_topics(limit: int = 50):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM hot_topics ORDER BY hot_score DESC, fetched_at DESC LIMIT ?",
        (limit,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def clear_old_topics():
    """清理7天前的热点"""
    conn = get_connection()
    conn.execute("DELETE FROM hot_topics WHERE fetched_at < datetime('now', '-7 days')")
    conn.commit()
    conn.close()

# --- Articles ---
def save_article(article: dict) -> int:
    conn = get_connection()
    cur = conn.execute(
        """INSERT INTO articles (topic_id, title, content, style, llm_model, status)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (article.get("topic_id"), article["title"], article["content"],
         article.get("style", ""), article.get("llm_model", ""), "draft"),
    )
    conn.commit()
    conn.close()
    return cur.lastrowid

def update_article(article_id: int, updates: dict):
    conn = get_connection()
    fields = []
    values = []
    for key, val in updates.items():
        fields.append(f"{key}=?")
        values.append(val)
    values.append(article_id)
    conn.execute(
        f"UPDATE articles SET {', '.join(fields)}, updated_at=CURRENT_TIMESTAMP WHERE id=?",
        values,
    )
    conn.commit()
    conn.close()

def get_articles(status: str = None):
    conn = get_connection()
    if status:
        rows = conn.execute(
            "SELECT * FROM articles WHERE status=? ORDER BY updated_at DESC", (status,)
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM articles ORDER BY updated_at DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_article(article_id: int):
    conn = get_connection()
    row = conn.execute("SELECT * FROM articles WHERE id=?", (article_id,)).fetchone()
    conn.close()
    return dict(row) if row else None

# --- App Config ---
def get_config(key: str, default: str = "") -> str:
    conn = get_connection()
    row = conn.execute("SELECT value FROM app_config WHERE key=?", (key,)).fetchone()
    conn.close()
    return row["value"] if row else default

def set_config(key: str, value: str):
    conn = get_connection()
    conn.execute(
        "INSERT OR REPLACE INTO app_config (key, value) VALUES (?, ?)",
        (key, value),
    )
    conn.commit()
    conn.close()
```

**步骤 3：写测试 `tests/test_models.py`**

```python
import pytest
from newsagent.models.schema import RawItem, HotTopic, Article, SourceConfig
from newsagent.database import init_db, get_all_sources, save_hot_topics, get_hot_topics


class TestModels:
    def test_raw_item_creation(self):
        item = RawItem(title="测试热点", url="https://example.com", source="zhihu")
        assert item.title == "测试热点"
        assert item.summary == ""
        assert item.hot_score is None

    def test_hot_topic_creation(self):
        topic = HotTopic(title="测试", url="https://example.com", source="zhihu")
        assert topic.merged_from == "[]"
        assert topic.is_read is False

    def test_article_status_default(self):
        article = Article(title="文章", content="内容")
        assert article.status == "draft"


class TestDatabase:
    def test_init_db(self):
        init_db()
        sources = get_all_sources()
        assert len(sources) >= 3  # zhihu, kr36, juejin
```

**步骤 4：验证**
```bash
cd /d/Desktop/newsagent
pip install -r requirements.txt
pytest tests/test_models.py -v
```

---

#### 任务 1.3：BaseSource 抽象类与统一源管理器

**涉及文件：**
- 新建：`D:\Desktop\newsagent\newsagent\sources\__init__.py`
- 新建：`D:\Desktop\newsagent\newsagent\sources\base.py`
- 新建：`D:\Desktop\newsagent\newsagent\sources\manager.py`
- 新建：`D:\Desktop\newsagent\tests\test_sources.py`

**步骤 1：实现 `base.py`**

```python
from abc import ABC, abstractmethod
from typing import List
from newsagent.models.schema import RawItem


class BaseSource(ABC):
    """所有新闻源的基类"""

    name: str = "base"
    enabled: bool = True

    @abstractmethod
    async def fetch(self) -> List[RawItem]:
        """抓取该源的热点列表"""
        pass

    @property
    def display_name(self) -> str:
        return self.name
```

**步骤 2：实现 `manager.py`**

```python
import logging
from typing import List, Optional
from newsagent.models.schema import RawItem
from newsagent.sources.base import BaseSource
from newsagent.sources.zhihu import ZhihuSource
from newsagent.sources.kr36 import Kr36Source
from newsagent.sources.juejin import JuejinSource
from newsagent.sources.rss import RSSSource
from newsagent.database import get_enabled_sources, add_source


logger = logging.getLogger(__name__)


def get_builtin_sources() -> List[BaseSource]:
    """返回所有内置源实例"""
    return [
        ZhihuSource(),
        Kr36Source(),
        JuejinSource(),
    ]


def get_rss_sources() -> List[RSSSource]:
    """从数据库加载用户配置的 RSS 源"""
    sources = []
    for row in get_enabled_sources():
        if row["type"] == "rss":
            import json
            config = json.loads(row["config"])
            sources.append(RSSSource(name=row["name"], feed_url=config.get("url", "")))
    return sources


def get_all_source_instances() -> List[BaseSource]:
    """获取所有启用的源实例（内置 + RSS）"""
    return get_builtin_sources() + get_rss_sources()


async def fetch_all() -> List[RawItem]:
    """抓取所有启用的新闻源，返回合并后的原始条目列表"""
    all_items: List[RawItem] = []
    sources = get_all_source_instances()

    for source in sources:
        try:
            items = await source.fetch()
            all_items.extend(items)
            logger.info(f"Fetched {len(items)} items from {source.name}")
        except Exception as e:
            logger.error(f"Failed to fetch from {source.name}: {e}")

    return all_items


def deduplicate(items: List[RawItem]) -> List[RawItem]:
    """简易去重：相同标题前缀的合并，取热度最高的"""
    seen = {}
    for item in items:
        key = item.title[:20]  # 取前20个字作为 key
        if key in seen:
            existing = seen[key]
            if item.hot_score and (not existing.hot_score or item.hot_score > existing.hot_score):
                seen[key] = item
        else:
            seen[key] = item
    return list(seen.values())
```

**步骤 3：写测试 `tests/test_sources.py`**

```python
import pytest
from newsagent.sources.base import BaseSource
from newsagent.models.schema import RawItem


class MockSource(BaseSource):
    name = "mock"
    async def fetch(self):
        return [RawItem(title="Mock热点", url="https://example.com", source="mock")]


@pytest.mark.asyncio
async def test_mock_source():
    source = MockSource()
    items = await source.fetch()
    assert len(items) == 1
    assert items[0].title == "Mock热点"


def test_source_display_name():
    source = MockSource()
    assert source.display_name == "mock"
```

**验证：**
```bash
pytest tests/test_sources.py -v
```

---

#### 任务 1.4：知乎热榜抓取

**涉及文件：**
- 新建：`D:\Desktop\newsagent\newsagent\sources\zhihu.py`
- 修改：`D:\Desktop\newsagent\newsagent\sources\manager.py`（已包含引入）

**步骤 1：实现 `zhihu.py`**

```python
import httpx
from datetime import datetime
from typing import List
from newsagent.sources.base import BaseSource
from newsagent.models.schema import RawItem


class ZhihuSource(BaseSource):
    name = "zhihu"
    display = "知乎热榜"

    API_URL = "https://www.zhihu.com/api/v3/feed/topstory/hot-lists"
    HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/plain, */*",
        "Referer": "https://www.zhihu.com/hot",
    }

    async def fetch(self) -> List[RawItem]:
        items = []
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(
                self.API_URL,
                headers=self.HEADERS,
                params={"limit": 50},
            )
            response.raise_for_status()
            data = response.json()

            for item in data.get("data", []):
                target = item.get("target", {})
                title = target.get("title", "")
                url = target.get("url", "")
                # 转为完整 URL
                if url.startswith("//"):
                    url = "https:" + url
                if not url.startswith("http"):
                    url = f"https://www.zhihu.com/question/{target.get('id', '')}"

                detail = item.get("detail", "")
                score = item.get("hot", 0)

                items.append(RawItem(
                    title=title,
                    url=url,
                    summary=detail,
                    hot_score=score,
                    source=self.name,
                    published_at=datetime.fromtimestamp(target.get("created", 0))
                    if target.get("created") else None,
                ))

        return items
```

**验证方式：**

由于依赖远程接口，写一个手动验证脚本：

```python
# scripts/test_zhihu.py
import asyncio
from newsagent.sources.zhihu import ZhihuSource

async def main():
    source = ZhihuSource()
    items = await source.fetch()
    for i, item in enumerate(items[:5], 1):
        print(f"{i}. [{item.hot_score}] {item.title}")
        print(f"   {item.url}\n")

asyncio.run(main())
```

预期输出：打印出知乎热榜前5条。

---

#### 任务 1.5：36氪热点抓取

**涉及文件：**
- 新建：`D:\Desktop\newsagent\newsagent\sources\kr36.py`

**步骤 1：实现 `kr36.py`**

36氪的热门列表一般来自 `https://36kr.com/api/newsflash` 或类似接口。我先使用常用端点：

```python
import httpx
from typing import List
from newsagent.sources.base import BaseSource
from newsagent.models.schema import RawItem


class Kr36Source(BaseSource):
    name = "kr36"
    display = "36氪"

    API_URL = "https://36kr.com/api/newsflash"
    HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/plain, */*",
        "Referer": "https://36kr.com/newsflashes",
    }

    async def fetch(self) -> List[RawItem]:
        items = []
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(
                self.API_URL,
                headers=self.HEADERS,
                params={"per_page": 50},
            )
            response.raise_for_status()
            data = response.json()

            # 根据实际的 36氪 API 响应结构调整
            news_list = data.get("data", {}).get("items", [])

            for item in news_list:
                title = item.get("title", "")
                if not title:
                    continue

                items.append(RawItem(
                    title=title,
                    url=item.get("news_url", ""),
                    summary=item.get("description", ""),
                    hot_score=None,
                    source=self.name,
                ))

        return items
```

> **注意：** 36氪的接口字段名可能随时间变化。如果上面不工作，测试后根据实际返回的 JSON 结构调整字段名。

---

#### 任务 1.6：掘金热门抓取

**涉及文件：**
- 新建：`D:\Desktop\newsagent\newsagent\sources\juejin.py`

```python
import httpx
from typing import List
from newsagent.sources.base import BaseSource
from newsagent.models.schema import RawItem


class JuejinSource(BaseSource):
    name = "juejin"
    display = "掘金"

    API_URL = "https://api.juejin.cn/recommend_api/v1/article/recommend_all_feed"
    HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Content-Type": "application/json",
    }

    async def fetch(self) -> List[RawItem]:
        items = []
        async with httpx.AsyncClient(timeout=15) as client:
            payload = {
                "client_type": "web",
                "cursor": "0",
                "limit": 50,
                "id_type": 2,
                "sort_type": 3,
            }
            response = await client.post(
                self.API_URL,
                headers=self.HEADERS,
                json=payload,
            )
            response.raise_for_status()
            data = response.json()

            for item in data.get("data", []):
                info = item.get("item_info", {})
                title = info.get("title", "")
                if not title:
                    continue

                author = info.get("author_user_info", {}).get("user_name", "")

                items.append(RawItem(
                    title=title,
                    url=f"https://juejin.cn/post/{info.get('article_id', '')}",
                    summary=f"作者: {author} | {info.get('brief_content', '')}",
                    hot_score=info.get("hot_count", 0),
                    source=self.name,
                ))

        return items
```

---

#### 任务 1.7：RSS 订阅源

**涉及文件：**
- 新建：`D:\Desktop\newsagent\newsagent\sources\rss.py`

```python
import feedparser
from typing import List
from datetime import datetime
from newsagent.sources.base import BaseSource
from newsagent.models.schema import RawItem


class RSSSource(BaseSource):
    name = "rss"

    def __init__(self, name: str = "自定义RSS", feed_url: str = ""):
        self._name = name
        self.feed_url = feed_url

    @property
    def display_name(self) -> str:
        return self._name

    async def fetch(self) -> List[RawItem]:
        items = []
        feed = feedparser.parse(self.feed_url)

        for entry in feed.entries[:50]:
            title = entry.get("title", "")
            if not title:
                continue

            published = None
            if entry.get("published_parsed"):
                published = datetime(*entry.published_parsed[:6])

            items.append(RawItem(
                title=title,
                url=entry.get("link", ""),
                summary=entry.get("summary", ""),
                hot_score=None,
                source=self._name,
                published_at=published,
            ))

        return items
```

---

#### 任务 1.8：配置管理模块

**涉及文件：**
- 新建：`D:\Desktop\newsagent\newsagent\config.py`

```python
import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    # LLM
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    deepseek_api_key: str = os.getenv("DEEPSEEK_API_KEY", "")
    llm_provider: str = os.getenv("LLM_PROVIDER", "claude")

    # WeChat
    wechat_appid: str = os.getenv("WECHAT_APPID", "")
    wechat_appsecret: str = os.getenv("WECHAT_APPSECRET", "")

    # Web
    host: str = os.getenv("HOST", "127.0.0.1")
    port: int = int(os.getenv("PORT", "8000"))

    # Database
    db_path: str = os.getenv("DB_PATH", "")


settings = Settings()
```

---

### Phase 2：LLM 适配器 + 文章生成 + CLI 交互

---

#### 任务 2.1：LLM 统一适配器

**涉及文件：**
- 新建：`D:\Desktop\newsagent\newsagent\writer\__init__.py`
- 新建：`D:\Desktop\newsagent\newsagent\writer\base.py`
- 新建：`D:\Desktop\newsagent\newsagent\writer\claude.py`
- 新建：`D:\Desktop\newsagent\newsagent\writer\openai.py`
- 新建：`D:\Desktop\newsagent\newsagent\writer\deepseek.py`
- 新建：`D:\Desktop\newsagent\newsagent\writer\styles.py`
- 新建：`D:\Desktop\newsagent\newsagent\writer\prompts.py`
- 新建：`D:\Desktop\newsagent\tests\test_writer.py`

**步骤 1：`base.py`**

```python
from abc import ABC, abstractmethod
from typing import Optional


class LLMClient(ABC):
    """LLM 适配器基类"""

    @abstractmethod
    async def generate_article(
        self,
        topic: str,
        context: str,
        style: str = "轻松解读",
        user_notes: str = "",
        max_length: int = 2000,
    ) -> str:
        """根据热点生成文章"""
        pass

    @abstractmethod
    def model_name(self) -> str:
        """返回当前使用的模型名称"""
        pass
```

**步骤 2：`styles.py`**

```python
# 写作风格预设
STYLES = {
    "深度分析": {
        "description": "3000字左右，数据驱动，逻辑严密，适合深度阅读",
        "word_count": 3000,
        "instructions": "请以深度分析的方式撰写，引用相关数据和案例，结构完整（引言→背景→分析→结论），语气专业客观。",
    },
    "轻松解读": {
        "description": "1500字左右，通俗易懂，适合公众号阅读",
        "word_count": 1500,
        "instructions": "请以轻松易懂的语言撰写，类比生活化，段落短小精悍，适当使用emoji，让普通读者也能理解。",
    },
    "快讯短评": {
        "description": "500字左右，快速点评，直击重点",
        "word_count": 500,
        "instructions": "请以精炼的短评方式撰写，开篇点题，快速给出观点和判断，不做冗长论述。",
    },
    "自定义": {
        "description": "用户自定义风格",
        "word_count": 0,
        "instructions": "",
    },
}


def get_style_info(style_name: str) -> dict:
    """获取风格配置"""
    return STYLES.get(style_name, STYLES["轻松解读"])
```

**步骤 3：`prompts.py`**

```python
def build_article_prompt(
    topic: str,
    context: str,
    style_name: str,
    style_instructions: str,
    word_count: int,
    user_notes: str = "",
) -> list:
    """构建文章生成的 prompt"""
    system_prompt = "你是一位资深科技与商业记者，擅长撰写高质量的中文文章。文章需要观点鲜明、信息准确、可读性强。"

    user_prompt = f"""请根据以下热点撰写一篇文章。

## 主题
{topic}

## 背景信息
{context}

## 写作要求
- 风格：{style_name}
- 目标字数：约{word_count}字
- 语言：中文
- 格式：Markdown
- 读者群体：微信公众号读者，包括科技从业者和普通大众
- 语气：{style_instructions}

## 额外要求
{user_notes if user_notes else "无"}

请直接输出文章正文（包含标题），不需要额外说明。"""

    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
```

**步骤 4：`claude.py`**

```python
from typing import Optional
from anthropic import AsyncAnthropic
from newsagent.writer.base import LLMClient
from newsagent.writer.styles import get_style_info
from newsagent.writer.prompts import build_article_prompt
from newsagent.config import settings


class ClaudeClient(LLMClient):
    def __init__(self, api_key: Optional[str] = None):
        self.client = AsyncAnthropic(api_key=api_key or settings.anthropic_api_key)
        self._model = "claude-sonnet-4-6"  # 使用最新模型

    def model_name(self) -> str:
        return f"Claude ({self._model})"

    async def generate_article(
        self,
        topic: str,
        context: str,
        style: str = "轻松解读",
        user_notes: str = "",
        max_length: int = 2000,
    ) -> str:
        style_info = get_style_info(style)
        messages = build_article_prompt(
            topic=topic,
            context=context,
            style_name=style,
            style_instructions=style_info["instructions"],
            word_count=style_info["word_count"] or max_length,
            user_notes=user_notes,
        )

        response = await self.client.messages.create(
            model=self._model,
            max_tokens=4000,
            system=messages[0]["content"],
            messages=[{"role": "user", "content": messages[1]["content"]}],
        )

        return response.content[0].text
```

**步骤 5：`openai.py`**

```python
from typing import Optional
from openai import AsyncOpenAI
from newsagent.writer.base import LLMClient
from newsagent.writer.styles import get_style_info
from newsagent.writer.prompts import build_article_prompt
from newsagent.config import settings


class OpenAIClient(LLMClient):
    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None):
        self.client = AsyncOpenAI(
            api_key=api_key or settings.openai_api_key,
            base_url=base_url,
        )
        self._model = "gpt-4o"
        self._base_url = base_url

    def model_name(self) -> str:
        name = "OpenAI"
        if self._base_url:
            name = "OpenAI-compatible"
        return f"{name} ({self._model})"

    async def generate_article(
        self,
        topic: str,
        context: str,
        style: str = "轻松解读",
        user_notes: str = "",
        max_length: int = 2000,
    ) -> str:
        style_info = get_style_info(style)
        messages = build_article_prompt(
            topic=topic,
            context=context,
            style_name=style,
            style_instructions=style_info["instructions"],
            word_count=style_info["word_count"] or max_length,
            user_notes=user_notes,
        )

        response = await self.client.chat.completions.create(
            model=self._model,
            max_tokens=4000,
            messages=messages,
        )

        return response.choices[0].message.content
```

**步骤 6：`deepseek.py`**

```python
from typing import Optional
from newsagent.writer.openai import OpenAIClient
from newsagent.config import settings


class DeepSeekClient(OpenAIClient):
    """DeepSeek 兼容 OpenAI API，只需换 base_url"""

    def __init__(self, api_key: Optional[str] = None):
        super().__init__(
            api_key=api_key or settings.deepseek_api_key,
            base_url="https://api.deepseek.com/v1",
        )
        self._model = "deepseek-chat"

    def model_name(self) -> str:
        return f"DeepSeek ({self._model})"
```

**步骤 7：写测试 `tests/test_writer.py`**

```python
import pytest
from newsagent.writer.base import LLMClient
from newsagent.writer.styles import STYLES, get_style_info
from newsagent.writer.prompts import build_article_prompt


class TestStyles:
    def test_all_styles_have_required_fields(self):
        for name, info in STYLES.items():
            assert "description" in info
            assert "instructions" in info
            assert "word_count" in info

    def test_get_style_info_default(self):
        info = get_style_info("不存在的风格")
        assert info["word_count"] == 1500  # 应该返回默认轻松解读


class TestPrompts:
    def test_build_article_prompt_structure(self):
        messages = build_article_prompt(
            topic="测试主题",
            context="背景",
            style_name="快讯短评",
            style_instructions="简短",
            word_count=500,
        )
        assert len(messages) == 2
        assert messages[0]["role"] == "system"
        assert messages[1]["role"] == "user"
        assert "测试主题" in messages[1]["content"]
```

**验证：**
```bash
pytest tests/test_writer.py -v
```

---

#### 任务 2.2：主入口与 CLI 命令

**涉及文件：**
- 新建：`D:\Desktop\newsagent\newsagent\main.py`
- 新建：`D:\Desktop\newsagent\newsagent\cli\__init__.py`
- 新建：`D:\Desktop\newsagent\newsagent\cli\hot.py`
- 新建：`D:\Desktop\newsagent\newsagent\cli\write.py`
- 新建：`D:\Desktop\newsagent\newsagent\cli\articles.py`
- 新建：`D:\Desktop\newsagent\newsagent\cli\config.py` (简化版)

**步骤 1：`main.py`**

```python
import asyncio
import click
from rich.console import Console
from newsagent.database import init_db

console = Console()


@click.group()
@click.version_option()
def cli():
    """📰 新闻热点写作 Agent"""
    init_db()


@cli.command()
def hot():
    """查看热点列表"""
    from newsagent.cli.hot import cmd_hot
    asyncio.run(cmd_hot())


@cli.command()
@click.argument("topic_id", type=int)
@click.option("--style", "-s", default="轻松解读", help="写作风格")
@click.option("--notes", "-n", default="", help="补充要点")
def write(topic_id, style, notes):
    """为热点生成文章"""
    from newsagent.cli.write import cmd_write
    asyncio.run(cmd_write(topic_id, style, notes))


@cli.command()
@click.option("--status", "-s", default=None, help="筛选状态")
def list(status):
    """查看文章列表"""
    from newsagent.cli.articles import cmd_list
    asyncio.run(cmd_list(status))


@cli.command()
@click.argument("article_id", type=int)
def preview(article_id):
    """预览文章"""
    from newsagent.cli.articles import cmd_preview
    asyncio.run(cmd_preview(article_id))


@cli.command()
@click.argument("article_id", type=int)
def publish(article_id):
    """发布文章到公众号"""
    from newsagent.cli.articles import cmd_publish
    asyncio.run(cmd_publish(article_id))


@cli.command()
@click.argument("article_id", type=int)
def edit(article_id):
    """编辑文章（打开文本编辑器）"""
    from newsagent.cli.articles import cmd_edit
    cmd_edit(article_id)


@cli.command()
@click.argument("source_id", type=int)
@click.argument("enabled", type=bool)
def toggle(source_id, enabled):
    """启用/禁用新闻源"""
    from newsagent.database import toggle_source
    toggle_source(source_id, enabled)
    console.print(f"[green]✅ 已{'启用' if enabled else '禁用'}源 #{source_id}[/green]")


@cli.command()
@click.option("--name", required=True, help="RSS 名称")
@click.option("--url", required=True, help="RSS feed URL")
def add_rss(name, url):
    """添加 RSS 订阅源"""
    import json
    from newsagent.database import add_source
    add_source(name, "rss", json.dumps({"url": url}))
    console.print(f"[green]✅ 已添加 RSS 源: {name}[/green]")


@cli.command()
@click.option("--provider", default=None, help="切换 LLM 模型")
def config(provider):
    """查看/修改配置"""
    from newsagent.cli.config import cmd_config
    asyncio.run(cmd_config(provider))


if __name__ == "__main__":
    cli()
```

**步骤 2：`cli/hot.py`**

```python
from rich.console import Console
from rich.table import Table
from rich.prompt import IntPrompt, Prompt
from newsagent.sources.manager import fetch_all, deduplicate
from newsagent.database import save_hot_topics, get_hot_topics, get_article, save_article, update_article

console = Console()


async def cmd_hot():
    # Step 1: Fetch
    with console.status("[bold green]抓取各源热点...") as status:
        raw_items = await fetch_all()
        items = deduplicate(raw_items)
        count = save_hot_topics(items)

    console.print(f"[green]✅ 共获取 {count} 条热点[/green]\n")

    # Step 2: Display
    topics = get_hot_topics(limit=30)
    if not topics:
        console.print("[yellow]暂无热点数据[/yellow]")
        return

    table = Table(title="📰 今日热点")
    table.add_column("#", style="dim", width=4)
    table.add_column("来源", width=8)
    table.add_column("热度", width=6)
    table.add_column("标题")

    for i, t in enumerate(topics, 1):
        hot_str = f"🔥{t['hot_score']}" if t["hot_score"] else "  -"
        source_map = {"zhihu": "知乎", "kr36": "36氪", "juejin": "掘金"}
        src = source_map.get(t["source"], t["source"])
        table.add_row(str(i), src, hot_str, t["title"])

    console.print(table)

    # Step 3: User selection
    choice = IntPrompt.ask("\n选择主题编号写文章", default=None, show_default=False)

    if choice and 1 <= choice <= len(topics):
        from newsagent.cli.write import cmd_write_with_topic
        await cmd_write_with_topic(topics[choice - 1])


async def refresh():
    """刷新热点（用于web）"""
    raw_items = await fetch_all()
    items = deduplicate(raw_items)
    count = save_hot_topics(items)
    return get_hot_topics(limit=50)
```

**步骤 3：`cli/write.py`**

```python
from rich.console import Console
from rich.prompt import Prompt, IntPrompt
from rich.markdown import Markdown
from newsagent.writer.styles import STYLES
from newsagent.config import settings
from newsagent.database import save_article, get_hot_topics

console = Console()


async def cmd_write_with_topic(topic):
    """从选中的热点写文章"""
    console.print(f"\n[bold]主题：[/bold]{topic['title']}")
    console.print(f"[dim]{topic.get('summary', '')[:200]}[/dim]\n")

    # 选择风格
    style_names = list(STYLES.keys())
    console.print("[bold]选择风格：[/bold]")
    for i, name in enumerate(style_names, 1):
        desc = STYLES[name]["description"]
        console.print(f"  {i}. {name} — {desc}")
    style_choice = IntPrompt.ask("风格", default=1)
    style = style_names[style_choice - 1] if 1 <= style_choice <= len(style_names) else "轻松解读"

    # 补充要点
    user_notes = Prompt.ask("补充要点（可选）", default="")

    # 生成文章
    with console.status(f"[bold green]正在用 {settings.llm_provider} 生成文章...") as status:
        article_content = await generate_article(
            topic=topic,
            style=style,
            user_notes=user_notes,
        )

    # 提取标题（第一行）
    lines = article_content.strip().split("\n")
    title = lines[0].strip("# ").strip() if lines else topic["title"]

    # 保存
    article_id = save_article({
        "topic_id": topic["id"],
        "title": title,
        "content": article_content,
        "style": style,
        "llm_model": settings.llm_provider,
    })

    console.print(f"\n[green]✅ 文章已保存 (ID: {article_id})[/green]\n")
    console.print(Markdown(article_content[:500] + "...\n"))
    console.print("[dim]使用 'newsagent edit {article_id}' 编辑[/dim]")
    console.print("[dim]使用 'newsagent preview {article_id}' 预览[/dim]")
    console.print("[dim]使用 'newsagent publish {article_id}' 发布[/dim]")


async def generate_article(topic, style: str, user_notes: str = "") -> str:
    """调用 LLM 生成文章"""
    if settings.llm_provider == "claude":
        from newsagent.writer.claude import ClaudeClient
        client = ClaudeClient()
    elif settings.llm_provider == "deepseek":
        from newsagent.writer.deepseek import DeepSeekClient
        client = DeepSeekClient()
    else:
        from newsagent.writer.openai import OpenAIClient
        client = OpenAIClient()

    return await client.generate_article(
        topic=topic["title"],
        context=topic.get("summary", ""),
        style=style,
        user_notes=user_notes,
    )


async def cmd_write(topic_id, style, notes):
    topics = get_hot_topics(limit=50)
    topic = next((t for t in topics if t["id"] == topic_id), None)
    if not topic:
        console.print("[red]❌ 未找到该热点[/red]")
        return
    await cmd_write_with_topic(topic)
```

**步骤 4：`cli/articles.py`**

```python
import os
import tempfile
import subprocess
from rich.console import Console
from rich.table import Table
from rich.markdown import Markdown
from rich.prompt import Confirm
from newsagent.database import get_articles, get_article, update_article

console = Console()


async def cmd_list(status=None):
    articles = get_articles(status)
    if not articles:
        console.print("[yellow]暂无文章[/yellow]")
        return

    table = Table(title="📄 文章列表")
    table.add_column("ID", style="dim", width=4)
    table.add_column("标题")
    table.add_column("风格", width=10)
    table.add_column("状态", width=12)
    table.add_column("更新时间")

    status_icons = {"draft": "📝", "reviewed": "✅", "publishing": "🔄", "published": "🚀"}

    for a in articles:
        icon = status_icons.get(a["status"], "📄")
        table.add_row(
            str(a["id"]),
            a["title"][:40],
            a.get("style", ""),
            f"{icon} {a['status']}",
            a.get("updated_at", "")[:10] if a.get("updated_at") else "",
        )

    console.print(table)


async def cmd_preview(article_id):
    article = get_article(article_id)
    if not article:
        console.print("[red]❌ 未找到文章[/red]")
        return

    console.print(f"\n[bold]标题：[/bold]{article['title']}")
    console.print(f"[bold]状态：[/bold]{article['status']}")
    console.print(f"[bold]模型：[/bold]{article.get('llm_model', '')}")
    console.print("\n" + "─" * 50)
    console.print(Markdown(article["content"]))
    console.print("─" * 50)


def cmd_edit(article_id):
    article = get_article(article_id)
    if not article:
        console.print("[red]❌ 未找到文章[/red]")
        return

    # 写入临时文件
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".md", delete=False, encoding="utf-8"
    ) as f:
        f.write(article["content"])
        temp_path = f.name

    # 打开默认编辑器
    editor = os.environ.get("EDITOR", "notepad.exe")
    console.print(f"[dim]打开编辑器 {editor}...[/dim]")
    subprocess.call([editor, temp_path])

    # 读取修改内容
    with open(temp_path, "r", encoding="utf-8") as f:
        new_content = f.read()

    os.unlink(temp_path)

    # 更新标题和内容
    lines = new_content.strip().split("\n")
    new_title = lines[0].strip("# ").strip() if lines else article["title"]
    update_article(article_id, {
        "title": new_title,
        "content": new_content,
    })
    console.print("[green]✅ 已更新文章[/green]")


async def cmd_publish(article_id):
    article = get_article(article_id)
    if not article:
        console.print("[red]❌ 未找到文章[/red]")
        return

    if article["status"] == "published":
        console.print("[yellow]⚠️ 文章已发布[/yellow]")
        return

    if not Confirm.ask(f"确认发布「{article['title']}」到公众号？"):
        return

    from newsagent.publisher.wechat import WeChatPublisher
    publisher = WeChatPublisher()

    with console.status("[bold green]发布到公众号...") as status:
        success = await publisher.publish(article)

    if success:
        update_article(article_id, {"status": "published"})
        console.print("[green]✅ 发布成功！[/green]")
    else:
        console.print("[red]❌ 发布失败，请检查公众号配置[/red]")
```

**步骤 5：`cli/config.py`**

```python
from rich.console import Console
from rich.table import Table
from newsagent.config import settings
from newsagent.database import get_config, set_config

console = Console()


async def cmd_config(provider=None):
    if provider:
        valid = ["claude", "openai", "deepseek"]
        if provider not in valid:
            console.print(f"[red]无效的 provider，可选: {', '.join(valid)}[/red]")
            return
        set_config("llm_provider", provider)
        settings.llm_provider = provider
        console.print(f"[green]✅ 已切换 LLM 为 {provider}[/green]")
        return

    # 显示当前配置
    table = Table(title="⚙️ 当前配置")
    table.add_column("配置项")
    table.add_column("值")
    table.add_row("LLM Provider", settings.llm_provider)
    table.add_row("Anthropic Key", f"{settings.anthropic_api_key[:8]}..." if settings.anthropic_api_key else "未设置")
    table.add_row("OpenAI Key", f"{settings.openai_api_key[:8]}..." if settings.openai_api_key else "未设置")
    table.add_row("DeepSeek Key", f"{settings.deepseek_api_key[:8]}..." if settings.deepseek_api_key else "未设置")
    table.add_row("微信 AppID", settings.wechat_appid or "未设置")
    console.print(table)
```

---

### Phase 3：Web 界面

---

#### 任务 3.1：FastAPI 应用基础

**涉及文件：**
- 新建：`D:\Desktop\newsagent\newsagent\web\__init__.py`
- 新建：`D:\Desktop\newsagent\newsagent\web\app.py`

```python
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import os

from newsagent.database import init_db

app = FastAPI(title="新闻热点写作 Agent")

# Templates & static files
templates_dir = os.path.join(os.path.dirname(__file__), "templates")
static_dir = os.path.join(os.path.dirname(__file__), "static")
os.makedirs(templates_dir, exist_ok=True)
os.makedirs(static_dir, exist_ok=True)

templates = Jinja2Templates(directory=templates_dir)
app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.on_event("startup")
async def startup():
    init_db()


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})
```

完整的 `app.py` 需要包含所有路由。建议用 APIRouter 拆分：

```
newsagent/web/routes/
├── __init__.py
├── hot.py         # 热点相关路由
├── articles.py    # 文章相关路由
└── settings.py    # 配置相关路由
```

然后在 `app.py` 中 `app.include_router()`。

---

#### 任务 3.2：Web 路由（热点 + 文章 + 配置）

**涉及文件：**
- 新建：`D:\Desktop\newsagent\newsagent\web\routes\__init__.py`
- 新建：`D:\Desktop\newsagent\newsagent\web\routes\hot.py`
- 新建：`D:\Desktop\newsagent\newsagent\web\routes\articles.py`
- 新建：`D:\Desktop\newsagent\newsagent\web\routes\settings.py`

**hot.py 核心路由：**

```python
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse
from newsagent.web.app import templates
from newsagent.cli.hot import refresh
from newsagent.database import get_hot_topics

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
async def hot_page(request: Request):
    topics = get_hot_topics(limit=50)
    return templates.TemplateResponse("hot.html", {
        "request": request,
        "topics": topics,
    })


@router.post("/api/refresh")
async def api_refresh():
    """手动刷新热点"""
    topics = await refresh()
    return JSONResponse([dict(t) for t in topics])


@router.get("/api/topics")
async def api_topics():
    topics = get_hot_topics(limit=50)
    return JSONResponse([dict(t) for t in topics])
```

**articles.py 核心路由：**

```python
@router.get("/articles", response_class=HTMLResponse)
async def articles_page(request: Request, status: str = None):
    articles = get_articles(status)
    return templates.TemplateResponse("articles.html", {
        "request": request, "articles": articles,
    })

@router.get("/articles/{id}", response_class=HTMLResponse)
async def article_edit_page(request: Request, id: int):
    article = get_article(id)
    return templates.TemplateResponse("article_edit.html", {
        "request": request, "article": article,
    })

@router.post("/api/articles/{id}/update")
async def api_update_article(id: int, title: str = Form(...), content: str = Form(...)):
    update_article(id, {"title": title, "content": content})
    return {"ok": True}

@router.post("/api/articles/{id}/publish")
async def api_publish_article(id: int):
    from newsagent.cli.articles import do_publish
    success = await do_publish(id)
    return {"ok": success}
```

#### 任务 3.3：Jinja2 模板

**涉及文件：**
- 新建：`D:\Desktop\newsagent\newsagent\web\templates\base.html`
- 新建：`D:\Desktop\newsagent\newsagent\web\templates\hot.html`
- 新建：`D:\Desktop\newsagent\newsagent\web\templates\articles.html`
- 新建：`D:\Desktop\newsagent\newsagent\web\templates\article_edit.html`
- 新建：`D:\Desktop\newsagent\newsagent\web\static\style.css`

**base.html 骨架：**

```html
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{% block title %}新闻热点写作{% endblock %}</title>
    <link rel="stylesheet" href="/static/style.css">
    <script defer src="https://cdn.jsdelivr.net/npm/alpinejs@3.x.x/dist/cdn.min.js"></script>
</head>
<body>
    <nav>
        <a href="/">🔥 热点</a>
        <a href="/articles">📄 文章</a>
        <a href="/settings">⚙️ 设置</a>
    </nav>
    <main>
        {% block content %}{% endblock %}
    </main>
</body>
</html>
```

**热点列表页的核心 Alpine.js 交互：**

```html
<div x-data="hotApp()">
  <button @click="refresh()">🔄 刷新热点</button>
  <template x-for="(topic, index) in topics" :key="topic.id">
    <div class="topic-item">
      <span x-text="index+1"></span>
      <span x-text="topic.source"></span>
      <span x-text="topic.title"></span>
      <button @click="writeArticle(topic.id)">写文章</button>
    </div>
  </template>
</div>
<script>
function hotApp() {
  return {
    topics: [],
    async refresh() {
      const resp = await fetch('/api/topics');
      this.topics = await resp.json();
    },
    writeArticle(topicId) {
      window.location.href = `/write/${topicId}`;
    },
    init() { this.refresh(); }
  }
}
</script>
```

---

### Phase 4：公众号发布 + 测试 + 文档

---

#### 任务 4.1：微信 API 发布模块

**涉及文件：**
- 新建：`D:\Desktop\newsagent\newsagent\publisher\__init__.py`
- 新建：`D:\Desktop\newsagent\newsagent\publisher\wechat.py`
- 新建：`D:\Desktop\newsagent\newsagent\publisher\templates.py`
- 新建：`D:\Desktop\newsagent\tests\test_publisher.py`

**wechat.py 核心：**

```python
import httpx
import time
from typing import Optional
from newsagent.config import settings
from newsagent.database import get_config, set_config
from newsagent.publisher.templates import markdown_to_wechat_html


class WeChatPublisher:
    """微信公众号发布器"""

    API_BASE = "https://api.weixin.qq.com/cgi-bin"

    def __init__(self):
        self.appid = settings.wechat_appid
        self.appsecret = settings.wechat_appsecret

    async def _get_access_token(self) -> Optional[str]:
        """获取或刷新 access_token"""
        token = get_config("wechat_access_token", "")
        expires_at = int(get_config("wechat_token_expires_at", "0"))

        if token and time.time() < expires_at:
            return token

        # 刷新 token
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self.API_BASE}/token",
                params={
                    "grant_type": "client_credential",
                    "appid": self.appid,
                    "secret": self.appsecret,
                },
            )
            data = resp.json()
            if "access_token" in data:
                set_config("wechat_access_token", data["access_token"])
                set_config("wechat_token_expires_at", str(int(time.time()) + data.get("expires_in", 7200)))
                return data["access_token"]
            else:
                raise Exception(f"获取 access_token 失败: {data}")

    async def create_draft(self, title: str, content_html: str) -> Optional[str]:
        """创建草稿，返回 draft_id"""
        token = await self._get_access_token()
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.API_BASE}/draft/add",
                params={"access_token": token},
                json={
                    "articles": [{
                        "title": title,
                        "content": content_html,
                        "need_open_comment": 1,
                        "only_fans_can_comment": 0,
                    }]
                },
            )
            data = resp.json()
            if "media_id" in data:
                return data["media_id"]
            else:
                raise Exception(f"创建草稿失败: {data}")

    async def submit_publish(self, media_id: str) -> Optional[str]:
        """提交发布，返回 publish_id"""
        token = await self._get_access_token()
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.API_BASE}/freepublish/submit",
                params={"access_token": token},
                json={"media_id": media_id},
            )
            data = resp.json()
            if "publish_id" in data:
                return data["publish_id"]
            else:
                raise Exception(f"发布失败: {data}")
```

**templates.py —— Markdown 转微信 HTML：**

```python
import re
import markdown


def markdown_to_wechat_html(md_content: str) -> str:
    """将 Markdown 转换为微信公众号兼容的 HTML"""
    # 标准 markdown 转 HTML
    extensions = [
        "markdown.extensions.extra",
        "markdown.extensions.codehilite",
    ]
    html = markdown.markdown(md_content, extensions=extensions)

    # 微信样式适配
    html = f'<section style="font-size: 16px; line-height: 1.8;">{html}</section>'

    return html
```

---

#### 任务 4.2：测试完善

**涉及文件：**
- 新建：`D:\Desktop\newsagent\tests\test_database.py`
- 新建：`D:\Desktop\newsagent\tests\test_cli.py`
- 新建：`D:\Desktop\newsagent\conftest.py`
- 修改：所有已有测试文件（补充覆盖）

**conftest.py：**

```python
import pytest
from newsagent.database import init_db


@pytest.fixture(autouse=True)
def setup_db():
    """每个测试前重置数据库"""
    import os
    from newsagent.database import DB_PATH
    # 使用内存数据库替代文件
    init_db()
    yield
```

**test_database.py 关键测试：**

```python
def test_save_and_get_topics():
    from newsagent.models.schema import RawItem
    from newsagent.database import save_hot_topics, get_hot_topics

    items = [
        RawItem(title="热点1", url="https://a.com", source="zhihu", hot_score=100),
        RawItem(title="热点2", url="https://b.com", source="kr36"),
    ]
    count = save_hot_topics(items)
    assert count == 2

    topics = get_hot_topics()
    assert len(topics) >= 2


def test_article_crud():
    from newsagent.database import save_article, get_article, update_article, get_articles

    aid = save_article({"title": "测试", "content": "内容", "style": "深度分析"})
    assert aid is not None

    article = get_article(aid)
    assert article["title"] == "测试"
    assert article["status"] == "draft"

    update_article(aid, {"status": "reviewed"})
    article = get_article(aid)
    assert article["status"] == "reviewed"

    articles = get_articles(status="reviewed")
    assert len(articles) > 0
```

---

#### 任务 4.3：README 与使用文档

**涉及文件：**
- 新建：`D:\Desktop\newsagent\README.md`

内容要点：
1. 项目简介
2. 快速开始（安装依赖 + 配置 `.env`）
3. CLI 使用说明（所有命令）
4. Web 使用说明
5. 添加 RSS 源
6. 配置 LLM（切换 Claude / OpenAI / DeepSeek）
7. 配置公众号发布
8. 项目结构

---

## 安装与使用

```bash
cd /d/Desktop/newsagent
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env
# 编辑 .env 填入 API Keys

# 使用 CLI
python -m newsagent.main hot

# 启动 Web
python -m newsagent.web.app
```

## 验证方式

每个任务都有明确的验证步骤。最终验证：

```bash
# 1. 测试全部通过
pytest -v

# 2. CLI 正常工作
python -m newsagent.main hot

# 3. Web 可访问
python -m newsagent.web.app
# 浏览器打开 http://127.0.0.1:8000
```

## 风险与注意事项

1. **新闻源接口可能变更** — 如果抓取失败，检查各源的实际返回 JSON 结构，更新对应解析代码
2. **微信公众号 API 需要配置** — 需提前在公众号后台获取 AppID 和 AppSecret，并配置 IP 白名单
3. **LLM API Key 敏感信息** — `.env` 已加入 `.gitignore`，注意不要误提交
4. **Windows 环境** — `subprocess` 打开编辑器的路径需要根据实际情况调整
5. **异步代码** — CLI 命令用 `asyncio.run()` 包装，Web 用 FastAPI 原生 async 支持
