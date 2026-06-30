from typing import Optional
from anthropic import AsyncAnthropic
from newsagent.writer.base import LLMClient
from newsagent.writer.styles import get_style_info
from newsagent.writer.prompts import build_article_prompt
from newsagent.config import settings


class ClaudeClient(LLMClient):
    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None, model: Optional[str] = None):
        kwargs = {"api_key": api_key or settings.anthropic_api_key}
        base = base_url or settings.anthropic_base_url
        if base:
            kwargs["base_url"] = base
        self.client = AsyncAnthropic(**kwargs)
        self._model = model or settings.anthropic_model or "claude-sonnet-4-6"

    def model_name(self) -> str:
        return f"Claude ({self._model})"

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
        response = await self.client.messages.create(
            model=self._model,
            max_tokens=4000,
            system=messages[0]["content"],
            messages=[{"role": "user", "content": messages[1]["content"]}],
        )
        return response.content[0].text
