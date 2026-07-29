"""热点相关路由"""
import json

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, RedirectResponse

from newsagent.cli.write import generate_article
from newsagent.database import get_hot_topics, save_article, save_hot_topics
from newsagent.sources.manager import deduplicate, fetch_all
from newsagent.web.template_utils import templates

router = APIRouter()

SOURCE_MAP = {"zhihu": "知乎", "kr36": "36氪", "juejin": "掘金"}


@router.get("/hot")
async def hot_page(request: Request):
    """热点列表页面"""
    return templates.TemplateResponse(
        "hot.html",
        {"request": request, "source_map": json.dumps(SOURCE_MAP, ensure_ascii=False)},
    )


@router.post("/api/hot/refresh")
async def api_hot_refresh():
    """手动刷新热点"""
    try:
        raw_items = await fetch_all()
        items = deduplicate(raw_items)
        count = save_hot_topics(items)
        return {"success": True, "count": count}
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)},
        )


@router.get("/api/hot/topics")
async def api_hot_topics():
    """获取热点列表"""
    topics = get_hot_topics(limit=50)
    return {"topics": topics}


@router.post("/api/hot/write")
async def api_hot_write(request: Request):
    """为热点生成文章"""
    try:
        body = await request.json()
        topic_id = body.get("topic_id")
        style = body.get("style", "轻松解读")
        notes = body.get("notes", "")

        topics = get_hot_topics(limit=50)
        topic = next((t for t in topics if t["id"] == topic_id), None)
        if not topic:
            return JSONResponse(
                status_code=404,
                content={"success": False, "error": "未找到该热点"},
            )

        article_content = await generate_article(
            topic=topic,
            style=style,
            user_notes=notes,
        )

        lines = article_content.strip().split("\n")
        title = lines[0].strip("# ").strip() if lines else topic["title"]

        from newsagent.config import settings

        article_id = save_article(
            {
                "topic_id": topic["id"],
                "title": title,
                "content": article_content,
                "style": style,
                "llm_model": settings.llm_provider,
            }
        )

        return {"success": True, "article_id": article_id}
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)},
        )
