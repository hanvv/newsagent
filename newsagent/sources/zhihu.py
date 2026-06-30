import httpx
from datetime import datetime
from typing import List

from newsagent.models.schema import RawItem
from newsagent.sources.base import BaseSource


class ZhihuSource(BaseSource):
    """知乎热榜抓取源"""

    name = "zhihu"

    API_URL = "https://www.zhihu.com/api/v3/feed/topstory/hot-lists"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Referer": "https://www.zhihu.com/hot",
    }

    async def fetch(self) -> List[RawItem]:
        """抓取知乎热榜"""
        items: List[RawItem] = []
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
                if not title:
                    continue
                url = target.get("url", "")
                if url.startswith("//"):
                    url = "https:" + url
                elif not url.startswith("http"):
                    url = f"https://www.zhihu.com/question/{target.get('id', '')}"
                score = item.get("hot", 0)
                items.append(
                    RawItem(
                        title=title,
                        url=url,
                        summary=target.get("excerpt", ""),
                        hot_score=score if isinstance(score, (int, float)) else None,
                        source=self.name,
                    )
                )
        return items
