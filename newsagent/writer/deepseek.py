from typing import Optional
from newsagent.writer.openai import OpenAIClient
from newsagent.config import settings


class DeepSeekClient(OpenAIClient):
    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        super().__init__(
            api_key=api_key or settings.deepseek_api_key,
            base_url="https://api.deepseek.com/v1",
            model=model or settings.deepseek_model or "deepseek-chat",
        )

    def model_name(self) -> str:
        return f"DeepSeek ({self._model})"
