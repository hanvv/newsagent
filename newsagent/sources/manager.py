import logging
from importlib import import_module
from typing import List

from newsagent.models.schema import RawItem
from newsagent.sources.base import BaseSource

logger = logging.getLogger(__name__)


def get_builtin_sources() -> List[BaseSource]:
    """返回所有已启用的内置源实例（检查数据库 enabled 标志）"""
    sources: List[BaseSource] = []

    # 查询数据库中哪些内置源是启用的
    try:
        from newsagent.database import get_all_sources
    except ImportError:
        return sources

    db_sources = get_all_sources()
    enabled_names = {s["name"] for s in db_sources if s["enabled"] and s["type"] == "builtin"}

    # Each entry: (module_name, class_name)
    entries = [
        ("newsagent.sources.zhihu", "ZhihuSource", "zhihu"),
        ("newsagent.sources.kr36", "Kr36Source", "kr36"),
        ("newsagent.sources.juejin", "JuejinSource", "juejin"),
    ]

    for mod_name, cls_name, src_name in entries:
        if src_name not in enabled_names:
            logger.info("Skipping disabled source: %s", src_name)
            continue
        try:
            mod = import_module(mod_name)
            cls = getattr(mod, cls_name)
            sources.append(cls())
        except (ImportError, AttributeError) as e:
            logger.warning("Failed to load source %s.%s: %s", mod_name, cls_name, e)

    return sources


def get_rss_sources() -> List[BaseSource]:
    """从数据库加载用户配置的 RSS 源"""
    sources: List[BaseSource] = []

    try:
        from newsagent.sources.rss import RSSSource
        from newsagent.database import get_enabled_sources
    except (ImportError, AttributeError) as e:
        logger.warning("Failed to load RSS module: %s", e)
        return sources

    import json

    for row in get_enabled_sources():
        if row["type"] == "rss":
            config = json.loads(row["config"])
            sources.append(
                RSSSource(name=row["name"], feed_url=config.get("url", ""))
            )

    return sources


def get_all_source_instances() -> List[BaseSource]:
    """获取所有启用的源实例"""
    return get_builtin_sources() + get_rss_sources()


async def fetch_all() -> List[RawItem]:
    """抓取所有启用的新闻源"""
    all_items: List[RawItem] = []
    sources = get_all_source_instances()

    for source in sources:
        try:
            items = await source.fetch()
            all_items.extend(items)
            logger.info("Fetched %d items from %s", len(items), source.name)
        except Exception as e:
            logger.error("Failed to fetch from %s: %s", source.name, e)

    return all_items


def deduplicate(items: List[RawItem]) -> List[RawItem]:
    """简易去重：相同标题前缀（前20字）的合并，取热度最高的"""
    seen: dict = {}
    for item in items:
        key = item.title[:20]
        if key in seen:
            existing = seen[key]
            if item.hot_score and (
                not existing.hot_score or item.hot_score > existing.hot_score
            ):
                seen[key] = item
        else:
            seen[key] = item
    return list(seen.values())
