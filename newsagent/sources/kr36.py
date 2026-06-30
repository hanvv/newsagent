import httpx
from datetime import datetime
from typing import List

from newsagent.models.schema import RawItem
from newsagent.sources.base import BaseSource


class Kr36Source(BaseSource):
    """36氪热点抓取源"""

    name = "kr36"

    API_URL = "https://36kr.com/api/newsflash"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Referer": "https://36kr.com/newsflashes",
    }

    async def fetch(self) -> List[RawItem]:
        """抓取36氪快讯"""
        items: List[RawItem] = []
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(
                self.API_URL,
                headers=self.HEADERS,
                params={"per_page": 50},
            )
            response.raise_for_status()
            data = response.json()
            news_list = data.get("data", {}).get("items", [])
            for item in news_list:
                title = item.get("title", "")
                if not title:
                    continue
                items.append(
                    RawItem(
                        title=title,
                        url=item.get("news_url", ""),
                        summary=item.get("description", ""),
                        hot_score=None,
                        source=self.name,
                    )
                )
        return items
