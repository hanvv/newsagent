from datetime import datetime
from typing import Optional
from pydantic import BaseModel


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
    merged_from: str = "[]"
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
    status: str = "draft"
    wechat_draft_id: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    published_at: Optional[datetime] = None


class AppConfig(BaseModel):
    """应用配置"""
    key: str
    value: str
