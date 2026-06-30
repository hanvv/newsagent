import markdown


def markdown_to_wechat_html(md_content: str) -> str:
    """将 Markdown 转换为微信公众号兼容的 HTML"""
    if not md_content:
        return '<section style="font-size: 16px; line-height: 1.8; letter-spacing: 0.5px;"></section>'

    extensions = [
        "markdown.extensions.extra",
        "markdown.extensions.codehilite",
    ]
    html = markdown.markdown(md_content, extensions=extensions)
    return f'<section style="font-size: 16px; line-height: 1.8; letter-spacing: 0.5px;">{html}</section>'
