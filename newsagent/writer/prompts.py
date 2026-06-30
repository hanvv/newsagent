def build_article_prompt(
    topic: str,
    context: str,
    style_name: str,
    style_instructions: str,
    word_count: int,
    user_notes: str = "",
) -> list:
    system_prompt = "你是一位资深科技与商业记者，擅长撰写高质量的中文文章。文章需要观点鲜明、信息准确、可读性强。"

    user_prompt = f"""请根据以下热点撰写一篇文章。

## 主题
{topic}

## 背景信息
{context}

## 写作要求
- 风格：{style_name}
- 目标字数：约{word_count}字
- 语言：中文
- 格式：Markdown
- 读者群体：微信公众号读者，包括科技从业者和普通大众
- 语气：{style_instructions}

## 额外要求
{user_notes if user_notes else "无"}

请直接输出文章正文（包含标题），不需要额外说明。"""

    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
