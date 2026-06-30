from rich.console import Console
from rich.prompt import IntPrompt
from rich.table import Table
from newsagent.database import get_hot_topics, save_hot_topics
from newsagent.sources.manager import deduplicate, fetch_all

console = Console()


async def cmd_hot():
    """查看热点列表并选择主题"""
    # Fetch
    with console.status("[bold green]正在抓取各源热点..."):
        raw_items = await fetch_all()
        items = deduplicate(raw_items)
        count = save_hot_topics(items)

    console.print(f"[green]共获取 {count} 条热点[/green]\n")

    # Display
    topics = get_hot_topics(limit=30)
    if not topics:
        console.print("[yellow]暂无热点数据[/yellow]")
        return

    table = Table(title="📰 今日热点")
    table.add_column("#", style="dim", width=4)
    table.add_column("来源", width=8)
    table.add_column("热度", width=8)
    table.add_column("标题")

    source_map = {"zhihu": "知乎", "kr36": "36氪", "juejin": "掘金"}

    for i, t in enumerate(topics, 1):
        src = source_map.get(t["source"], t["source"])
        hot_str = f"🔥 {t['hot_score']}" if t["hot_score"] else "  -"
        table.add_row(str(i), src, hot_str, t["title"])

    console.print(table)

    # Selection
    choice = IntPrompt.ask("\n选择编号写文章", default=None, show_default=False)
    if choice and 1 <= choice <= len(topics):
        from newsagent.cli.write import cmd_write_with_topic

        await cmd_write_with_topic(topics[choice - 1])


async def refresh() -> list:
    """刷新热点（供 Web 使用）"""
    raw_items = await fetch_all()
    items = deduplicate(raw_items)
    count = save_hot_topics(items)
    console.print(f"[green]已刷新，共 {count} 条热点[/green]")
    return get_hot_topics(limit=50)
