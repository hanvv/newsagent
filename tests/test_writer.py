import pytest
from newsagent.writer.base import LLMClient
from newsagent.writer.styles import STYLES, get_style_info
from newsagent.writer.prompts import build_article_prompt


class TestStyles:
    def test_all_styles_have_required_fields(self):
        for name, info in STYLES.items():
            assert "description" in info
            assert "instructions" in info
            assert "word_count" in info

    def test_get_style_info_default(self):
        info = get_style_info("不存在的风格")
        assert info["word_count"] == 1500

    def test_get_style_info_existing(self):
        info = get_style_info("深度分析")
        assert info["word_count"] == 3000


class TestPrompts:
    def test_build_article_prompt_structure(self):
        messages = build_article_prompt(
            topic="测试主题",
            context="背景",
            style_name="快讯短评",
            style_instructions="简短",
            word_count=500,
        )
        assert len(messages) == 2
        assert messages[0]["role"] == "system"
        assert messages[1]["role"] == "user"
        assert "测试主题" in messages[1]["content"]
        assert "快讯短评" in messages[1]["content"]

    def test_build_prompt_with_user_notes(self):
        messages = build_article_prompt(
            topic="测试",
            context="",
            style_name="轻松解读",
            style_instructions="易懂",
            word_count=1500,
            user_notes="请加入个人观点",
        )
        assert "请加入个人观点" in messages[1]["content"]


class TestClients:
    def test_claude_client_imports(self):
        from newsagent.writer.claude import ClaudeClient

        client = ClaudeClient(api_key="sk-test")
        assert "Claude" in client.model_name()

    def test_openai_client_imports(self):
        from newsagent.writer.openai import OpenAIClient

        client = OpenAIClient(api_key="sk-test")
        assert "OpenAI" in client.model_name()

    def test_deepseek_client_imports(self):
        from newsagent.writer.deepseek import DeepSeekClient

        client = DeepSeekClient(api_key="sk-test")
        assert "DeepSeek" in client.model_name()
        assert "deepseek" in client._base_url
