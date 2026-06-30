from abc import ABC, abstractmethod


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
