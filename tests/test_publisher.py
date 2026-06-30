import pytest
from newsagent.publisher.templates import markdown_to_wechat_html


class TestTemplates:
    def test_markdown_to_html(self):
        md = "# 标题\n\n这是**加粗**文字"
        html = markdown_to_wechat_html(md)
        assert "标题" in html
        assert "加粗" in html
        assert "section" in html

    def test_markdown_code_block(self):
        md = "`code`"
        html = markdown_to_wechat_html(md)
        assert "code" in html

    def test_empty_content(self):
        html = markdown_to_wechat_html("")
        assert "section" in html
