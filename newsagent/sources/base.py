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
