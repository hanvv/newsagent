import json
import os
import sqlite3
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from newsagent.models.schema import RawItem

# Database path: project root / newsagent.db
_db_path = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "newsagent.db",
)


def _get_connection() -> sqlite3.Connection:
    """Get a SQLite connection with WAL mode."""
    conn = sqlite3.connect(_db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    """Initialize database tables and seed data."""
    conn = _get_connection()
    try:
        cursor = conn.cursor()

        cursor.executescript("""
            CREATE TABLE IF NOT EXISTS sources (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                name        TEXT UNIQUE NOT NULL,
                type        TEXT NOT NULL DEFAULT 'builtin',
                config      TEXT NOT NULL DEFAULT '{}',
                enabled     INTEGER NOT NULL DEFAULT 1,
                created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS hot_topics (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                title       TEXT NOT NULL,
                url         TEXT NOT NULL,
                summary     TEXT DEFAULT '',
                hot_score   INTEGER,
                source      TEXT NOT NULL,
                merged_from TEXT DEFAULT '[]',
                fetched_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_read     INTEGER DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS articles (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                topic_id        INTEGER,
                title           TEXT NOT NULL,
                content         TEXT NOT NULL,
                style           TEXT DEFAULT '',
                llm_model       TEXT DEFAULT '',
                status          TEXT DEFAULT 'draft',
                wechat_draft_id TEXT,
                created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                published_at    TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS app_config (
                key   TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
        """)

        # Seed built-in sources if the table is empty
        cursor.execute("SELECT COUNT(*) FROM sources")
        if cursor.fetchone()[0] == 0:
            builtin_sources = [
                ("zhihu", "builtin", json.dumps({"url": "https://www.zhihu.com/hot"})),
                ("kr36", "builtin", json.dumps({"url": "https://www.36kr.com/hot"})),
                ("juejin", "builtin", json.dumps({"url": "https://juejin.cn/hot"})),
            ]
            cursor.executemany(
                "INSERT INTO sources (name, type, config) VALUES (?, ?, ?)",
                builtin_sources,
            )
            conn.commit()

        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Sources CRUD
# ---------------------------------------------------------------------------

def get_all_sources() -> List[Dict[str, Any]]:
    """Get all sources."""
    conn = _get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM sources ORDER BY id")
        return [dict(row) for row in cursor.fetchall()]
    finally:
        conn.close()


def get_enabled_sources() -> List[Dict[str, Any]]:
    """Get enabled sources only."""
    conn = _get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM sources WHERE enabled = 1 ORDER BY id")
        return [dict(row) for row in cursor.fetchall()]
    finally:
        conn.close()


def add_source(name: str, type: str = "builtin", config: str = "{}") -> int:
    """Add a new source. Returns the new source id."""
    conn = _get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO sources (name, type, config) VALUES (?, ?, ?)",
            (name, type, config),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def toggle_source(source_id: int, enabled: bool) -> None:
    """Enable or disable a source."""
    conn = _get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE sources SET enabled = ? WHERE id = ?",
            (1 if enabled else 0, source_id),
        )
        conn.commit()
    finally:
        conn.close()


def delete_source(source_id: int) -> None:
    """Delete a source by id."""
    conn = _get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM sources WHERE id = ?", (source_id,))
        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Hot Topics CRUD
# ---------------------------------------------------------------------------

def save_hot_topics(topics: list) -> int:
    """批量保存热点（先清空全部旧数据再写入）。返回保存数量。"""
    conn = _get_connection()
    try:
        cursor = conn.cursor()
        now = datetime.utcnow().isoformat()

        # 全量刷新：删除所有旧热点（已禁用源的数据也会被清除）
        cursor.execute("DELETE FROM hot_topics")

        count = 0
        for item in topics:
            if isinstance(item, RawItem):
                cursor.execute(
                    """INSERT INTO hot_topics
                       (title, url, summary, hot_score, source, fetched_at)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (item.title, item.url, item.summary, item.hot_score, item.source, now),
                )
            elif isinstance(item, dict):
                cursor.execute(
                    """INSERT INTO hot_topics
                       (title, url, summary, hot_score, source, fetched_at)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (
                        item["title"],
                        item["url"],
                        item.get("summary", ""),
                        item.get("hot_score"),
                        item.get("source", ""),
                        now,
                    ),
                )
            if cursor.rowcount > 0:
                count += 1
        conn.commit()
        return count
    finally:
        conn.close()


def get_hot_topics(limit: int = 50) -> List[Dict[str, Any]]:
    """Get hot topics sorted by hot score descending."""
    conn = _get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM hot_topics ORDER BY hot_score DESC NULLS LAST LIMIT ?",
            (limit,),
        )
        return [dict(row) for row in cursor.fetchall()]
    finally:
        conn.close()


def clear_old_topics() -> int:
    """Clear hot topics older than 7 days. Returns count of deleted rows."""
    conn = _get_connection()
    try:
        cursor = conn.cursor()
        seven_days_ago = (datetime.utcnow() - timedelta(days=7)).isoformat()
        cursor.execute(
            "DELETE FROM hot_topics WHERE fetched_at < ?",
            (seven_days_ago,),
        )
        deleted = cursor.rowcount
        conn.commit()
        return deleted
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Articles CRUD
# ---------------------------------------------------------------------------

def save_article(article: dict) -> int:
    """Save an article and return its id."""
    conn = _get_connection()
    try:
        cursor = conn.cursor()
        now = datetime.utcnow().isoformat()
        cursor.execute(
            """INSERT INTO articles
               (topic_id, title, content, style, llm_model, status, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                article.get("topic_id"),
                article["title"],
                article["content"],
                article.get("style", ""),
                article.get("llm_model", ""),
                article.get("status", "draft"),
                now,
                now,
            ),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def update_article(article_id: int, updates: dict) -> None:
    """Update an article with partial fields."""
    allowed_fields = {
        "topic_id", "title", "content", "style", "llm_model",
        "status", "wechat_draft_id", "published_at",
    }
    sets = []
    values = []
    for key, value in updates.items():
        if key in allowed_fields:
            sets.append(f"{key} = ?")
            values.append(value)
    if not sets:
        return

    sets.append("updated_at = ?")
    values.append(datetime.utcnow().isoformat())
    values.append(article_id)

    conn = _get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            f"UPDATE articles SET {', '.join(sets)} WHERE id = ?",
            values,
        )
        conn.commit()
    finally:
        conn.close()


def get_articles(status: Optional[str] = None) -> List[Dict[str, Any]]:
    """Get articles, optionally filtered by status."""
    conn = _get_connection()
    try:
        cursor = conn.cursor()
        if status:
            cursor.execute(
                "SELECT * FROM articles WHERE status = ? ORDER BY created_at DESC",
                (status,),
            )
        else:
            cursor.execute("SELECT * FROM articles ORDER BY created_at DESC")
        return [dict(row) for row in cursor.fetchall()]
    finally:
        conn.close()


def get_article(article_id: int) -> Optional[Dict[str, Any]]:
    """Get a single article by id."""
    conn = _get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM articles WHERE id = ?", (article_id,))
        row = cursor.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def delete_article(article_id: int) -> bool:
    """删除文章。返回是否找到并删除了记录。"""
    conn = _get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM articles WHERE id = ?", (article_id,))
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# App Config CRUD
# ---------------------------------------------------------------------------

def get_config(key: str, default: str = "") -> str:
    """Get a config value by key."""
    conn = _get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT value FROM app_config WHERE key = ?", (key,))
        row = cursor.fetchone()
        return row["value"] if row else default
    finally:
        conn.close()


def set_config(key: str, value: str) -> None:
    """Set a config value (insert or replace)."""
    conn = _get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT OR REPLACE INTO app_config (key, value) VALUES (?, ?)",
            (key, value),
        )
        conn.commit()
    finally:
        conn.close()
