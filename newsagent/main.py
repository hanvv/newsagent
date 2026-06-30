import asyncio

import click
from newsagent.database import init_db


@click.group()
@click.version_option(version="0.1.0", prog_name="newsagent")
def cli():
    """新闻热点写作 Agent"""
    init_db()


@cli.command()
def hot():
    """查看热点列表并选择主题"""
    from newsagent.cli.hot import cmd_hot

    asyncio.run(cmd_hot())


@cli.command()
@click.argument("topic_id", type=int)
@click.option("--style", "-s", default="轻松解读", help="写作风格")
@click.option("--notes", "-n", default="", help="补充要点")
def write(topic_id, style, notes):
    """为指定热点生成文章"""
    from newsagent.cli.write import cmd_write

    asyncio.run(cmd_write(topic_id, style, notes))


@cli.command()
@click.option("--status", "-s", default=None, help="筛选状态 (draft/reviewed/published)")
def list(status):
    """查看文章列表"""
    from newsagent.cli.articles import cmd_list

    asyncio.run(cmd_list(status))


@cli.command()
@click.argument("article_id", type=int)
def preview(article_id):
    """预览文章"""
    from newsagent.cli.articles import cmd_preview

    asyncio.run(cmd_preview(article_id))


@cli.command()
@click.argument("article_id", type=int)
def publish(article_id):
    """发布文章到公众号"""
    from newsagent.cli.articles import cmd_publish

    asyncio.run(cmd_publish(article_id))


@cli.command()
@click.argument("article_id", type=int)
def edit(article_id):
    """编辑文章"""
    from newsagent.cli.articles import cmd_edit

    cmd_edit(article_id)


@cli.command()
@click.argument("source_id", type=int)
@click.argument("enabled", type=bool)
def toggle(source_id, enabled):
    """启用/禁用新闻源"""
    from newsagent.database import toggle_source

    toggle_source(source_id, enabled)
    click.echo(f"已{'启用' if enabled else '禁用'}源 #{source_id}")


@cli.command()
@click.option("--name", required=True, help="RSS 名称")
@click.option("--url", required=True, help="RSS feed URL")
def add_rss(name, url):
    """添加 RSS 订阅源"""
    import json
    from newsagent.database import add_source

    add_source(name, "rss", json.dumps({"url": url}))
    click.echo(f"已添加 RSS 源: {name}")


@cli.command()
@click.option("--provider", default=None, help="切换 LLM 提供方 (claude/openai/deepseek)")
@click.option("--model", "-m", default=None, help="指定模型名称（如 gpt-4o-mini、deepseek-chat）")
def config(provider, model):
    """查看/修改配置"""
    from newsagent.cli.config import cmd_config

    asyncio.run(cmd_config(provider, model))


if __name__ == "__main__":
    cli()
