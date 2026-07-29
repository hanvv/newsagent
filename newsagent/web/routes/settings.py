"""设置相关路由"""
import json

from fastapi import APIRouter, Form, Request
from fastapi.responses import JSONResponse

from newsagent.config import settings
from newsagent.database import add_source, get_all_sources, set_config, toggle_source
from newsagent.web.template_utils import templates

router = APIRouter()

SOURCE_MAP = {"zhihu": "知乎", "kr36": "36氪", "juejin": "掘金"}


@router.get("/settings")
async def settings_page(request: Request):
    """设置页面"""
    sources = get_all_sources()
    return templates.TemplateResponse(
        "settings.html",
        {
            "request": request,
            "sources": sources,
            "current_provider": settings.llm_provider,
            "anthropic_base_url": settings.anthropic_base_url,
            "openai_base_url": settings.openai_base_url,
            "anthropic_model": settings.anthropic_model,
            "openai_model": settings.openai_model,
            "deepseek_model": settings.deepseek_model,
            "source_map": json.dumps(SOURCE_MAP, ensure_ascii=False),
        },
    )


@router.post("/api/settings/llm")
async def api_settings_llm(
    provider: str = Form(...),
    anthropic_base_url: str = Form(""),
    openai_base_url: str = Form(""),
    anthropic_model: str = Form(""),
    openai_model: str = Form(""),
    deepseek_model: str = Form(""),
):
    """切换 LLM Provider 并更新 Base URL 和模型配置"""
    valid = ["claude", "openai", "deepseek"]
    if provider not in valid:
        return JSONResponse(
            status_code=400,
            content={"success": False, "error": f"无效 provider，可选: {', '.join(valid)}"},
        )
    set_config("llm_provider", provider)
    set_config("anthropic_base_url", anthropic_base_url)
    set_config("openai_base_url", openai_base_url)
    set_config("anthropic_model", anthropic_model)
    set_config("openai_model", openai_model)
    set_config("deepseek_model", deepseek_model)
    settings.llm_provider = provider
    settings.anthropic_base_url = anthropic_base_url
    settings.openai_base_url = openai_base_url
    settings.anthropic_model = anthropic_model if anthropic_model else settings.anthropic_model
    settings.openai_model = openai_model if openai_model else settings.openai_model
    settings.deepseek_model = deepseek_model if deepseek_model else settings.deepseek_model
    return {"success": True, "provider": provider}


@router.post("/api/settings/sources/add")
async def api_settings_sources_add(name: str = Form(...), url: str = Form(...)):
    """添加 RSS 源"""
    if not name or not url:
        return JSONResponse(
            status_code=400,
            content={"success": False, "error": "名称和 URL 不能为空"},
        )
    try:
        add_source(name, "rss", json.dumps({"url": url}))
        return {"success": True}
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)},
        )


@router.post("/api/settings/sources/{source_id}/toggle")
async def api_settings_sources_toggle(source_id: int, enabled: bool = Form(...)):
    """启停新闻源"""
    try:
        toggle_source(source_id, enabled)
        return {"success": True}
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)},
        )
