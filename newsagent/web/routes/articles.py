"""文章相关路由"""
import json

from fastapi import APIRouter, Form, Request
from fastapi.responses import JSONResponse

from newsagent.database import delete_article, get_article, get_articles, update_article
from newsagent.web.template_utils import templates

router = APIRouter()

SOURCE_MAP = {"zhihu": "知乎", "kr36": "36氪", "juejin": "掘金"}


@router.get("/articles")
async def articles_page(request: Request):
    """文章列表页面"""
    return templates.TemplateResponse(
        "articles.html",
        {"request": request, "source_map": json.dumps(SOURCE_MAP, ensure_ascii=False)},
    )


@router.get("/articles/{article_id}")
async def article_edit_page(request: Request, article_id: int):
    """文章编辑页面"""
    article = get_article(article_id)
    if not article:
        return templates.TemplateResponse(
            "article_edit.html",
            {
                "request": request,
                "article": None,
                "source_map": json.dumps(SOURCE_MAP, ensure_ascii=False),
            },
        )
    return templates.TemplateResponse(
        "article_edit.html",
        {
            "request": request,
            "article": article,
            "source_map": json.dumps(SOURCE_MAP, ensure_ascii=False),
        },
    )


@router.get("/api/articles")
async def api_articles(status: str = None):
    """获取文章列表 API"""
    articles = get_articles(status=status)
    return {"articles": articles}


@router.get("/api/articles/{article_id}")
async def api_article(article_id: int):
    """获取单篇文章数据 API"""
    article = get_article(article_id)
    if not article:
        return JSONResponse(
            status_code=404,
            content={"success": False, "error": "未找到文章"},
        )
    return {"article": article}


@router.post("/api/articles/{article_id}/update")
async def api_article_update(
    article_id: int,
    title: str = Form(...),
    content: str = Form(...),
):
    """更新文章 API"""
    article = get_article(article_id)
    if not article:
        return JSONResponse(
            status_code=404,
            content={"success": False, "error": "未找到文章"},
        )

    update_article(article_id, {"title": title, "content": content})
    return {"success": True}


@router.post("/api/articles/{article_id}/publish")
async def api_article_publish(article_id: int):
    """发布文章 API"""
    article = get_article(article_id)
    if not article:
        return JSONResponse(
            status_code=404,
            content={"success": False, "error": "未找到文章"},
        )

    if article["status"] == "published":
        return JSONResponse(
            status_code=400,
            content={"success": False, "error": "文章已发布"},
        )

    try:
        from newsagent.publisher.wechat import WeChatPublisher

        publisher = WeChatPublisher()
        success = await publisher.publish(article)

        if success:
            update_article(article_id, {"status": "published"})
            return {"success": True}
        else:
            return JSONResponse(
                status_code=500,
                content={"success": False, "error": "发布失败，请检查公众号配置"},
            )
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": f"发布失败: {str(e)}"},
        )


@router.delete("/api/articles/{article_id}")
async def api_article_delete(article_id: int):
    """删除文章 API"""
    deleted = delete_article(article_id)
    if not deleted:
        return JSONResponse(
            status_code=404,
            content={"success": False, "error": "未找到文章"},
        )
    return {"success": True}
