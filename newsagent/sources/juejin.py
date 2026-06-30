import httpx
from datetime import datetime
from typing import List

from newsagent.models.schema import RawItem
from newsagent.sources.base import BaseSource


class JuejinSource(BaseSource):
    """掘金热门抓取源"""

    name = "juejin"

    API_URL = "https://api.juejin.cn/recommend_api/v1/article/recommend_all_feed"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Content-Type": "application/json",
    }

    async def fetch(self) -> List[RawItem]:
        """抓取掘金推荐"""
        items: List[RawItem] = []
        payload = {
            "client_type": "web",
            "cursor": "0",
            "limit": 50,
            "id_type": 2,
            "sort_type": 3,
        }
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.post(
                self.API_URL,
                headers=self.HEADERS,
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
            for entry in data.get("data", []):
                info = entry.get("item_info", {})
                title = info.get("title", "")
                if not title:
                    continue
                items.append(
                    RawItem(
                        title=title,
                        url=f"https://juejin.cn/post/{info.get('article_id', '')}",
                        summary=info.get("brief_content", ""),
                        hot_score=info.get("hot_count", 0),
                        source=self.name,
                    )
                )
        return items
