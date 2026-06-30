from typing import Optional
from openai import AsyncOpenAI
from newsagent.writer.base import LLMClient
from newsagent.writer.styles import get_style_info
from newsagent.writer.prompts import build_article_prompt
from newsagent.config import settings


class OpenAIClient(LLMClient):
    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None, model: Optional[str] = None):
        url = base_url or settings.openai_base_url or ""
        # 自动补全 /v1（OpenAI SDK 需要 endpoint 路径）
        if url and not url.rstrip("/").endswith("/v1"):
            url = url.rstrip("/") + "/v1"
        self.client = AsyncOpenAI(
            api_key=api_key or settings.openai_api_key,
            base_url=url or None,
        )
        self._model = model or settings.openai_model or "gpt-4o"
        self._base_url = url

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
