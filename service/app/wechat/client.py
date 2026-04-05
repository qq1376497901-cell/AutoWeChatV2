from typing import List, Optional
from datetime import datetime
import httpx
from app.core.config import settings


class WechatAPIClient:
    def __init__(self, base_url: str = None):
        self.base_url = base_url or settings.WECHAT_API_BASE_URL

    async def _get(self, endpoint: str, params: dict = None) -> dict:
        url = f"{self.base_url}{endpoint}"
        if params is None:
            params = {}
        params["format"] = "json"
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            return response.json()

    async def get_sessions(self, keyword: str = None) -> List[dict]:
        """获取最近会话列表"""
        params = {}
        if keyword:
            params["keyword"] = keyword
        result = await self._get("/api/v1/session", params)
        return result.get("items", [])

    async def get_chatrooms(self, keyword: str = None) -> List[dict]:
        """获取群聊列表"""
        params = {}
        if keyword:
            params["keyword"] = keyword
        result = await self._get("/api/v1/chatroom", params)
        return result.get("items", [])

    async def get_contacts(self, keyword: str = None) -> List[dict]:
        """获取联系人列表"""
        params = {}
        if keyword:
            params["keyword"] = keyword
        result = await self._get("/api/v1/contact", params)
        return result.get("items", [])

    async def get_chatlog(
        self,
        talker: str,
        time_start: datetime,
        time_end: datetime,
        sender: str = None,
        keyword: str = None,
        limit: int = 100
    ) -> List[dict]:
        """获取聊天记录（支持分批请求）"""
        time_str = f"{time_start.strftime('%Y-%m-%d')}~{time_end.strftime('%Y-%m-%d')}"
        all_messages = []
        batch_size = 200  # 每批请求200条
        offset = 0

        while len(all_messages) < limit:
            current_batch = min(batch_size, limit - len(all_messages))
            params = {
                "time": time_str,
                "talker": talker,
                "limit": current_batch,
                "offset": offset
            }
            if sender:
                params["sender"] = sender
            if keyword:
                params["keyword"] = keyword

            batch = await self._get("/api/v1/chatlog", params)
            if not batch or len(batch) == 0:
                break

            all_messages.extend(batch)
            offset += len(batch)

            # 如果返回数量少于请求数量，说明没有更多了
            if len(batch) < current_batch:
                break

        return all_messages[:limit]
