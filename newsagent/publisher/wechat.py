import httpx
import time
from typing import Optional
from newsagent.config import settings
from newsagent.database import get_config, set_config
from newsagent.publisher.templates import markdown_to_wechat_html


class WeChatPublisher:
    """微信公众号发布器"""

    API_BASE = "https://api.weixin.qq.com/cgi-bin"

    def __init__(self):
        self.appid = settings.wechat_appid
        self.appsecret = settings.wechat_appsecret

    async def _get_access_token(self) -> str:
        """获取或刷新 access_token"""
        if not self.appid or not self.appsecret:
            raise ValueError("请先在 .env 中配置 WECHAT_APPID 和 WECHAT_APPSECRET")

        token = get_config("wechat_access_token", "")
        expires_at = int(get_config("wechat_token_expires_at", "0"))

        if token and time.time() < expires_at:
            return token

        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self.API_BASE}/token",
                params={
                    "grant_type": "client_credential",
                    "appid": self.appid,
                    "secret": self.appsecret,
                },
            )
            data = resp.json()
            if "access_token" in data:
                set_config("wechat_access_token", data["access_token"])
                set_config(
                    "wechat_token_expires_at",
                    str(int(time.time()) + data.get("expires_in", 7200)),
                )
                return data["access_token"]
            raise Exception(f"获取 access_token 失败: {data}")

    async def create_draft(self, title: str, content_html: str) -> Optional[str]:
        """创建草稿，返回 media_id"""
        token = await self._get_access_token()
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.API_BASE}/draft/add",
                params={"access_token": token},
                json={
                    "articles": [
                        {
                            "title": title,
                            "content": content_html,
                            "need_open_comment": 1,
                            "only_fans_can_comment": 0,
                        }
                    ]
                },
            )
            data = resp.json()
            if "media_id" in data:
                return data["media_id"]
            raise Exception(f"创建草稿失败: {data}")

    async def submit_publish(self, media_id: str) -> Optional[str]:
        """提交发布，返回 publish_id"""
        token = await self._get_access_token()
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.API_BASE}/freepublish/submit",
                params={"access_token": token},
                json={"media_id": media_id},
            )
            data = resp.json()
            if "publish_id" in data:
                return data["publish_id"]
            raise Exception(f"发布失败: {data}")

    async def publish(self, article: dict) -> bool:
        """发布文章完整流程: Markdown → 草稿 → 发布"""
        content_html = markdown_to_wechat_html(article.get("content", ""))
        media_id = await self.create_draft(article.get("title", ""), content_html)
        if media_id:
            publish_id = await self.submit_publish(media_id)
            return bool(publish_id)
        return False
