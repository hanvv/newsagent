import pytest
from newsagent.models.schema import RawItem, HotTopic, Article, SourceConfig


class TestModels:
    def test_raw_item_defaults(self):
        item = RawItem(title="测试热点", url="https://example.com", source="zhihu")
        assert item.title == "测试热点"
        assert item.summary == ""
        assert item.hot_score is None

    def test_hot_topic_defaults(self):
        topic = HotTopic(title="测试", url="https://example.com", source="zhihu")
        assert topic.merged_from == "[]"
        assert topic.is_read is False

    def test_article_status_default(self):
        article = Article(title="文章", content="内容")
        assert article.status == "draft"


class TestDatabase:
    def test_init_and_seed(self):
        from newsagent.database import init_db, get_all_sources
        init_db()
        sources = get_all_sources()
        assert len(sources) >= 3  # zhihu, kr36, juejin

    def test_save_and_get_topics(self):
        from newsagent.database import save_hot_topics, get_hot_topics
        items = [
            RawItem(title="热点1", url="https://a.com", source="zhihu", hot_score=100),
            RawItem(title="热点2", url="https://b.com", source="kr36"),
        ]
        count = save_hot_topics(items)
        assert count == 2
        topics = get_hot_topics()
        assert len(topics) >= 2

    def test_article_crud(self):
        from newsagent.database import save_article, get_article, update_article, get_articles
        aid = save_article({"title": "测试", "content": "内容", "style": "深度分析"})
        assert aid is not None
        article = get_article(aid)
        assert article["title"] == "测试"
        assert article["status"] == "draft"
        update_article(aid, {"status": "reviewed"})
        article = get_article(aid)
        assert article["status"] == "reviewed"
        articles = get_articles(status="reviewed")
        assert len(articles) > 0

    def test_config(self):
        from newsagent.database import get_config, set_config
        set_config("test_key", "test_value")
        assert get_config("test_key") == "test_value"
        assert get_config("not_exists", "default") == "default"
