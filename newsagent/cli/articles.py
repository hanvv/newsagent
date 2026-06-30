import os
import subprocess
import tempfile

from rich.console import Console
from rich.markdown import Markdown
from rich.prompt import Confirm
from rich.table import Table
from newsagent.database import get_article, get_articles, update_article

console = Console()


async def cmd_list(status=None):
    """查看文章列表"""
    articles = get_articles(status)
    if not articles:
        console.print("[yellow]暂无文章[/yellow]")
        return

    table = Table(title="📄 文章列表")
    table.add_column("ID", style="dim", width=4)
    table.add_column("标题")
    table.add_column("风格", width=10)
    table.add_column("状态", width=12)
    table.add_column("更新时间")

    status_icons = {"draft": "📝", "reviewed": "✅", "publishing": "🔄", "published": "🚀"}

    for a in articles:
        icon = status_icons.get(a["status"], "📄")
        updated = (a.get("updated_at") or "")[:10]
        table.add_row(str(a["id"]), a["title"][:40], a.get("style", ""), f"{icon} {a['status']}", updated)

    console.print(table)


async def cmd_preview(article_id: int):
    """预览文章"""
    article = get_article(article_id)
    if not article:
        console.print("[red]未找到文章[/red]")
        return

    console.print(f"\n[bold]标题：[/bold]{article['title']}")
    console.print(f"[bold]状态：[/bold]{article['status']}")
    console.print(f"[bold]模型：[/bold]{article.get('llm_model', '')}")
    console.print("\n" + "─" * 50)
    console.print(Markdown(article["content"]))
    console.print("─" * 50)


def cmd_edit(article_id: int):
    """编辑文章"""
    article = get_article(article_id)
    if not article:
        console.print("[red]未找到文章[/red]")
        return

    # 写入临时文件
    f = tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False, encoding="utf-8")
    f.write(article["content"])
    temp_path = f.name
    f.close()

    # 打开编辑器
    editor = os.environ.get("EDITOR", "notepad.exe")
    console.print(f"[dim]打开编辑器 {editor}...[/dim]")
    subprocess.call([editor, temp_path])

    # 读取修改
    with open(temp_path, "r", encoding="utf-8") as f:
        new_content = f.read()
    os.unlink(temp_path)

    lines = new_content.strip().split("\n")
    new_title = lines[0].strip("# ").strip() if lines else article["title"]

    update_article(article_id, {"title": new_title, "content": new_content})
    console.print("[green]✅ 文章已更新[/green]")


async def cmd_publish(article_id: int):
    """发布文章到公众号"""
    article = get_article(article_id)
    if not article:
        console.print("[red]未找到文章[/red]")
        return
    if article["status"] == "published":
        console.print("[yellow]文章已发布，无需重复操作[/yellow]")
        return
    if not Confirm.ask(f"确认发布「{article['title']}」到公众号？"):
        return

    from newsagent.publisher.wechat import WeChatPublisher

    publisher = WeChatPublisher()

    with console.status("[bold green]正在发布到公众号..."):
        try:
            success = await publisher.publish(article)
        except Exception as e:
            console.print(f"[red]发布失败: {e}[/red]")
            return

    if success:
        update_article(article_id, {"status": "published"})
        console.print("[green]✅ 发布成功！[/green]")
    else:
        console.print("[red]❌ 发布失败，请检查公众号配置[/red]")
