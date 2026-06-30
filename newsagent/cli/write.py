from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import IntPrompt, Prompt
from newsagent.config import settings
from newsagent.database import get_hot_topics, save_article
from newsagent.writer.styles import STYLES

console = Console()


async def cmd_write_with_topic(topic: dict):
    """从选中的热点生成文章"""
    console.print(f"\n[bold]主题：[/bold]{topic['title']}")
    console.print(f"[dim]{topic.get('summary', '')[:200]}[/dim]\n")

    # Style selection
    style_names = list(STYLES.keys())
    console.print("[bold]选择写作风格：[/bold]")
    for i, name in enumerate(style_names, 1):
        desc = STYLES[name]["description"]
        console.print(f"  [cyan]{i}.[/cyan] {name} — {desc}")
    style_choice = IntPrompt.ask("风格", default=1)
    style = style_names[style_choice - 1] if 1 <= style_choice <= len(style_names) else "轻松解读"

    # User notes
    user_notes = Prompt.ask("补充要点（可选，直接回车跳过）", default="")

    # Generate
    with console.status(f"[bold green]正在使用 {settings.llm_provider} 生成文章..."):
        article_content = await generate_article(
            topic=topic,
            style=style,
            user_notes=user_notes,
        )

    # Extract title from first line
    lines = article_content.strip().split("\n")
    title = lines[0].strip("# ").strip() if lines else topic["title"]

    # Save
    article_id = save_article({
        "topic_id": topic["id"],
        "title": title,
        "content": article_content,
        "style": style,
        "llm_model": settings.llm_provider,
    })

    console.print(f"\n[green]✅ 文章已保存 (ID: {article_id})[/green]")
    console.print(Panel(Markdown(article_content[:500] + "...\n"), title="预览"))
    console.print(f"\n下一步: [bold]newsagent edit {article_id}[/bold] 编辑")
    console.print(f"       [bold]newsagent preview {article_id}[/bold] 预览")
    console.print(f"       [bold]newsagent publish {article_id}[/bold] 发布")


async def generate_article(topic: dict, style: str, user_notes: str = "") -> str:
    """根据当前配置的 LLM 生成文章"""
    provider = settings.llm_provider

    if provider == "claude":
        from newsagent.writer.claude import ClaudeClient

        client = ClaudeClient()
    elif provider == "deepseek":
        from newsagent.writer.deepseek import DeepSeekClient

        client = DeepSeekClient()
    else:
        from newsagent.writer.openai import OpenAIClient

        client = OpenAIClient()

    return await client.generate_article(
        topic=topic["title"],
        context=topic.get("summary", ""),
        style=style,
        user_notes=user_notes,
    )


async def cmd_write(topic_id: int, style: str, notes: str):
    """根据 topic_id 写文章"""
    topics = get_hot_topics(limit=50)
    topic = next((t for t in topics if t["id"] == topic_id), None)
    if not topic:
        console.print("[red]未找到该热点[/red]")
        return
    await cmd_write_with_topic(topic)
