from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from newsagent.database import init_db
from newsagent.web.template_utils import static_dir, templates

app = FastAPI(title="新闻热点写作 Agent")

app.mount("/static", StaticFiles(directory=static_dir), name="static")

from newsagent.web.routes.hot import router as hot_router
from newsagent.web.routes.articles import router as articles_router
from newsagent.web.routes.settings import router as settings_router

app.include_router(hot_router)
app.include_router(articles_router)
app.include_router(settings_router)


@app.on_event("startup")
async def startup():
    init_db()


@app.get("/")
async def root():
    return RedirectResponse(url="/hot")


if __name__ == "__main__":
    import uvicorn
    from newsagent.config import settings

    uvicorn.run(app, host=settings.host, port=settings.port)
