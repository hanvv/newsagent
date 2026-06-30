import feedparser
from datetime import datetime
from typing import List

from newsagent.models.schema import RawItem
from newsagent.sources.base import BaseSource


class RSSSource(BaseSource):
    """RSS 订阅源"""

    name = "rss"

    def __init__(self, name: str = "自定义RSS", feed_url: str = ""):
        self._name = name
        self.feed_url = feed_url

    @property
    def display_name(self) -> str:
        return self._name

    async def fetch(self) -> List[RawItem]:
        """解析 RSS/Atom feed 获取条目"""
        items: List[RawItem] = []
        feed = feedparser.parse(self.feed_url)
        for entry in feed.entries[:50]:
            title = entry.get("title", "")
            if not title:
                continue
            published = None
            if entry.get("published_parsed"):
                published = datetime(*entry.published_parsed[:6])
            items.append(
                RawItem(
                    title=title,
                    url=entry.get("link", ""),
                    summary=entry.get("summary", ""),
                    hot_score=None,
                    source=self._name,
                    published_at=published,
                )
            )
        return items
