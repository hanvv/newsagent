import httpx
import pytest
from newsagent.sources.base import BaseSource
from newsagent.models.schema import RawItem


class MockSource(BaseSource):
    """Mock source for testing"""

    name = "mock"

    async def fetch(self):
        return [
            RawItem(title="Mock热点", url="https://example.com", source="mock"),
        ]


class FailingSource(BaseSource):
    """Mock source that raises on fetch"""

    name = "failing"

    async def fetch(self):
        raise RuntimeError("Fetch failed intentionally")


# ---------------------------------------------------------------------------
# BaseSource abstract class
# ---------------------------------------------------------------------------


def test_base_source_cannot_instantiate():
    """BaseSource is abstract -- cannot be instantiated directly"""
    with pytest.raises(TypeError):
        BaseSource()  # type: ignore


def test_base_source_default_attributes():
    """Verify default class attributes on BaseSource"""
    assert BaseSource.name == "base"
    assert BaseSource.enabled is True


# ---------------------------------------------------------------------------
# MockSource concrete implementation
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_mock_source_fetch():
    source = MockSource()
    items = await source.fetch()
    assert len(items) == 1
    assert items[0].title == "Mock热点"
    assert items[0].url == "https://example.com"
    assert items[0].source == "mock"


def test_source_display_name():
    source = MockSource()
    assert source.display_name == "mock"


@pytest.mark.asyncio
async def test_source_multiple_fetches_return_new_list():
    """Each fetch call returns a fresh list"""
    source = MockSource()
    items1 = await source.fetch()
    items2 = await source.fetch()
    assert items1 is not items2
    assert items1 == items2


# ---------------------------------------------------------------------------
# deduplicate
# ---------------------------------------------------------------------------

# Titles that share the same first 20 characters but differ after that
SAME_PREFIX = "一二三四五六七八九十" * 2  # exactly 20 characters


@pytest.mark.asyncio
async def test_deduplicate_same_prefix_merges():
    from newsagent.sources.manager import deduplicate

    items = [
        RawItem(
            title=SAME_PREFIX + "A",
            url="https://a.com",
            source="zhihu",
            hot_score=100,
        ),
        RawItem(
            title=SAME_PREFIX + "B",
            url="https://b.com",
            source="kr36",
            hot_score=200,
        ),
    ]
    result = deduplicate(items)
    assert len(result) == 1  # first 20 chars identical, merged
    assert result[0].hot_score == 200  # keep the one with higher score
    assert result[0].source == "kr36"


def test_deduplicate_different_prefixes():
    from newsagent.sources.manager import deduplicate

    items = [
        RawItem(
            title="第一类热点标题AAAA",
            url="https://a.com",
            source="zhihu",
            hot_score=100,
        ),
        RawItem(
            title="第二类热点标题BBBB",
            url="https://b.com",
            source="kr36",
            hot_score=200,
        ),
    ]
    # First 20 chars differ ("第一类热点标题AAAA" vs "第二类热点标题BBBB")
    result = deduplicate(items)
    assert len(result) == 2


def test_deduplicate_keeps_first_when_no_hot_score():
    from newsagent.sources.manager import deduplicate

    items = [
        RawItem(
            title=SAME_PREFIX + "X",
            url="https://a.com",
            source="zhihu",
        ),
        RawItem(
            title=SAME_PREFIX + "Y",
            url="https://b.com",
            source="kr36",
        ),
    ]
    result = deduplicate(items)
    # Both have hot_score=None, so first one is kept
    assert len(result) == 1
    assert result[0].source == "zhihu"


def test_deduplicate_empty_list():
    from newsagent.sources.manager import deduplicate

    result = deduplicate([])
    assert result == []


def test_deduplicate_prefers_higher_score():
    from newsagent.sources.manager import deduplicate

    items = [
        RawItem(
            title=SAME_PREFIX + "C",
            url="https://a.com",
            source="zhihu",
            hot_score=50,
        ),
        RawItem(
            title=SAME_PREFIX + "D",
            url="https://b.com",
            source="kr36",
            hot_score=500,
        ),
    ]
    result = deduplicate(items)
    assert len(result) == 1
    assert result[0].hot_score == 500
    assert result[0].source == "kr36"


# ---------------------------------------------------------------------------
# get_builtin_sources / get_all_source_instances
# ---------------------------------------------------------------------------


def test_get_builtin_sources_loads_stubs():
    from newsagent.sources.manager import get_builtin_sources
    from newsagent.database import get_all_sources, toggle_source

    # 确保数据库中的内置源是启用的
    for s in get_all_sources():
        if s["type"] == "builtin" and not s["enabled"]:
            toggle_source(s["id"], True)

    sources = get_builtin_sources()
    # Stub files exist, so all 3 should load
    names = {s.name for s in sources}
    assert "zhihu" in names
    assert "kr36" in names
    assert "juejin" in names


def test_get_all_source_instances():
    from newsagent.sources.manager import get_all_source_instances

    instances = get_all_source_instances()
    assert len(instances) >= 3
    for s in instances:
        assert isinstance(s, BaseSource)


# ---------------------------------------------------------------------------
# fetch_all
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_fetch_all_with_stubs():
    """Stub sources return [] so fetch_all returns empty"""
    from newsagent.sources.manager import fetch_all

    items = await fetch_all()
    assert isinstance(items, list)


@pytest.mark.asyncio
async def test_fetch_all_continues_on_error(monkeypatch):
    """If one source fails, others still run"""
    from newsagent.sources.manager import fetch_all

    def mock_builtin_with_failure():
        return [MockSource(), FailingSource(), MockSource()]

    monkeypatch.setattr(
        "newsagent.sources.manager.get_builtin_sources", mock_builtin_with_failure
    )
    monkeypatch.setattr(
        "newsagent.sources.manager.get_rss_sources", lambda: []
    )

    items = await fetch_all()
    # 2 MockSources each return 1 item = 2 total; FailingSource raises
    assert len(items) == 2


# ---------------------------------------------------------------------------
# Source parsing logic tests (using mock HTTP / feedparser responses)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_zhihu_source_parses_mock_response(monkeypatch):
    """用Mock代替真实HTTP请求测试知乎源的解析逻辑"""
    from newsagent.sources.zhihu import ZhihuSource

    async def mock_get(self, url, **kwargs):
        class MockResponse:
            def raise_for_status(self):
                pass

            def json(self):
                return {
                    "data": [
                        {
                            "target": {
                                "title": "知乎测试热点",
                                "url": "//www.zhihu.com/question/123",
                                "id": "123",
                                "excerpt": "摘要内容",
                            },
                            "hot": 100000,
                        }
                    ]
                }

        return MockResponse()

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_get)
    source = ZhihuSource()
    items = await source.fetch()
    assert len(items) == 1
    assert items[0].title == "知乎测试热点"
    assert items[0].source == "zhihu"
    assert items[0].hot_score == 100000
    assert items[0].url == "https://www.zhihu.com/question/123"


@pytest.mark.asyncio
async def test_zhihu_source_skips_empty_title(monkeypatch):
    """空标题的条目应被跳过"""
    from newsagent.sources.zhihu import ZhihuSource

    async def mock_get(self, url, **kwargs):
        class MockResponse:
            def raise_for_status(self):
                pass

            def json(self):
                return {
                    "data": [
                        {"target": {"title": "", "url": "", "id": "1"}},
                        {"target": {"title": "有效标题", "url": "//example.com", "id": "2"}},
                    ]
                }

        return MockResponse()

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_get)
    source = ZhihuSource()
    items = await source.fetch()
    assert len(items) == 1
    assert items[0].title == "有效标题"


@pytest.mark.asyncio
async def test_zhihu_source_https_prefix_fix(monkeypatch):
    """URL 以 // 开头时自动补 https:"""
    from newsagent.sources.zhihu import ZhihuSource

    async def mock_get(self, url, **kwargs):
        class MockResponse:
            def raise_for_status(self):
                pass

            def json(self):
                return {
                    "data": [
                        {
                            "target": {
                                "title": "测试",
                                "url": "//www.zhihu.com/question/456",
                                "id": "456",
                            },
                            "hot": 50000,
                        }
                    ]
                }

        return MockResponse()

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_get)
    source = ZhihuSource()
    items = await source.fetch()
    assert items[0].url == "https://www.zhihu.com/question/456"


@pytest.mark.asyncio
async def test_kr36_source_parses_mock_response(monkeypatch):
    """用Mock代替真实HTTP请求测试36氪源的解析逻辑"""
    from newsagent.sources.kr36 import Kr36Source

    async def mock_get(self, url, **kwargs):
        class MockResponse:
            def raise_for_status(self):
                pass

            def json(self):
                return {
                    "data": {
                        "items": [
                            {
                                "title": "36氪测试快讯",
                                "news_url": "https://36kr.com/p/123",
                                "description": "快讯描述内容",
                            }
                        ]
                    }
                }

        return MockResponse()

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_get)
    source = Kr36Source()
    items = await source.fetch()
    assert len(items) == 1
    assert items[0].title == "36氪测试快讯"
    assert items[0].source == "kr36"
    assert items[0].url == "https://36kr.com/p/123"
    assert items[0].summary == "快讯描述内容"
    assert items[0].hot_score is None


@pytest.mark.asyncio
async def test_kr36_source_skips_empty_title(monkeypatch):
    """空标题条目应被跳过"""
    from newsagent.sources.kr36 import Kr36Source

    async def mock_get(self, url, **kwargs):
        class MockResponse:
            def raise_for_status(self):
                pass

            def json(self):
                return {
                    "data": {
                        "items": [
                            {"title": ""},
                            {"title": "有效标题", "news_url": "https://36kr.com/p/2"},
                        ]
                    }
                }

        return MockResponse()

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_get)
    source = Kr36Source()
    items = await source.fetch()
    assert len(items) == 1
    assert items[0].title == "有效标题"


@pytest.mark.asyncio
async def test_juejin_source_parses_mock_response(monkeypatch):
    """用Mock代替真实HTTP请求测试掘金源的解析逻辑"""
    from newsagent.sources.juejin import JuejinSource

    async def mock_post(self, url, **kwargs):
        class MockResponse:
            def raise_for_status(self):
                pass

            def json(self):
                return {
                    "data": [
                        {
                            "item_info": {
                                "title": "掘金测试文章",
                                "article_id": "789",
                                "brief_content": "文章摘要内容",
                                "hot_count": 9999,
                            }
                        }
                    ]
                }

        return MockResponse()

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)
    source = JuejinSource()
    items = await source.fetch()
    assert len(items) == 1
    assert items[0].title == "掘金测试文章"
    assert items[0].source == "juejin"
    assert items[0].url == "https://juejin.cn/post/789"
    assert items[0].summary == "文章摘要内容"
    assert items[0].hot_score == 9999


@pytest.mark.asyncio
async def test_juejin_source_skips_empty_title(monkeypatch):
    """空标题条目应被跳过"""
    from newsagent.sources.juejin import JuejinSource

    async def mock_post(self, url, **kwargs):
        class MockResponse:
            def raise_for_status(self):
                pass

            def json(self):
                return {
                    "data": [
                        {"item_info": {"title": "", "article_id": "0"}},
                        {
                            "item_info": {
                                "title": "有效文章",
                                "article_id": "101",
                                "hot_count": 100,
                            }
                        },
                    ]
                }

        return MockResponse()

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)
    source = JuejinSource()
    items = await source.fetch()
    assert len(items) == 1
    assert items[0].title == "有效文章"


@pytest.mark.asyncio
async def test_rss_source_parses_mock_feed(monkeypatch):
    """用Mock代替feedparser解析测试RSS源的解析逻辑"""
    from newsagent.sources.rss import RSSSource

    class MockEntry:
        def __init__(self, title, link, summary, published_parsed=None):
            self.title = title
            self.link = link
            self.summary = summary
            self.published_parsed = published_parsed

        def get(self, key, default=None):
            return getattr(self, key, default)

    class MockFeed:
        entries = [
            MockEntry(
                title="RSS测试文章",
                link="https://example.com/post/1",
                summary="RSS摘要",
                published_parsed=(2024, 1, 15, 10, 30, 0),
            )
        ]

    monkeypatch.setattr("feedparser.parse", lambda url: MockFeed())
    source = RSSSource(name="测试RSS", feed_url="https://example.com/feed.xml")
    items = await source.fetch()
    assert len(items) == 1
    assert items[0].title == "RSS测试文章"
    assert items[0].url == "https://example.com/post/1"
    assert items[0].summary == "RSS摘要"
    assert items[0].source == "测试RSS"
    assert items[0].published_at is not None
    assert items[0].hot_score is None


@pytest.mark.asyncio
async def test_rss_source_skips_empty_title(monkeypatch):
    """空标题条目应被跳过"""
    from newsagent.sources.rss import RSSSource

    class MockEntry:
        def __init__(self, title, link=""):
            self.title = title
            self.link = link
            self.summary = ""

        def get(self, key, default=None):
            return getattr(self, key, default)

    class MockFeed:
        entries = [
            MockEntry(title=""),
            MockEntry(title="有效RSS条目", link="https://example.com/2"),
        ]

    monkeypatch.setattr("feedparser.parse", lambda url: MockFeed())
    source = RSSSource(feed_url="https://example.com/feed.xml")
    items = await source.fetch()
    assert len(items) == 1
    assert items[0].title == "有效RSS条目"


@pytest.mark.asyncio
async def test_rss_source_display_name():
    """测试 RSSSource 的 display_name 属性"""
    from newsagent.sources.rss import RSSSource

    source = RSSSource(name="我的订阅", feed_url="https://example.com/rss")
    assert source.display_name == "我的订阅"
    assert source.name == "rss"

