from typing import List
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime

from app.models import Message, WechatUser
from app.core.config import settings


class AIRecommendService:
    """AI推荐服务 - 模拟实现"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def generate_recommendations(
        self,
        contact_id: int,
        style: str = "friendly",
        custom_prompt: str = None,
        context_count: int = 10
    ) -> List[str]:
        """
        生成AI回复推荐（模拟实现）
        实际项目中需要调用真实的AI API
        """
        # 获取最近消息上下文
        messages = await self._get_recent_messages(contact_id, context_count)

        # 根据风格生成不同的推荐（模拟）
        style_recommendations = {
            "formal": [
                "好的，我已知悉，会尽快处理。",
                "收到，我这边确认后给您回复。",
                "明白了，我会安排相关事宜。"
            ],
            "friendly": [
                "好的呀，我马上看看！",
                "没问题，放心交给我吧～",
                "收到收到，这就帮您处理！"
            ],
            "concise": [
                "好的。",
                "收到。",
                "明白。"
            ],
            "humorous": [
                "收到！这就开动～ 🚀",
                "没问题，包在我身上！💪",
                "好嘞，您瞧好吧！😎"
            ]
        }

        # 如果有自定义提示词，使用自定义风格
        if custom_prompt:
            return [
                f"根据您的要求：{custom_prompt[:30]}...",
                "这是一个基于自定义提示的回复示例",
                "实际使用时会调用AI生成真实回复"
            ]

        return style_recommendations.get(style, style_recommendations["friendly"])

    async def _get_recent_messages(self, contact_id: int, count: int) -> List[Message]:
        """获取最近的消息上下文"""
        # 先获取联系人的wxid
        contact = await self.db.get(WechatUser, contact_id)
        if not contact:
            return []

        query = (
            select(Message)
            .where(Message.talker_id == contact_id)
            .order_by(desc(Message.msg_time))
            .limit(count)
        )
        result = await self.db.execute(query)
        messages = list(result.scalars().all())
        return list(reversed(messages))  # 按时间正序返回


# 实际项目中使用的真实AI服务（需要配置API Key）
"""
from openai import AsyncOpenAI

class RealAIRecommendService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.client = AsyncOpenAI(
            api_key=settings.ai_api_key,
            base_url=settings.ai_base_url
        )

    async def generate_recommendations(
        self,
        contact_id: int,
        style: str = "friendly",
        custom_prompt: str = None,
        context_count: int = 10
    ) -> List[str]:
        # 获取消息上下文
        messages = await self._get_recent_messages(contact_id, context_count)

        # 构建提示词
        system_prompt = self._build_system_prompt(style, custom_prompt)
        user_prompt = self._build_user_prompt(messages)

        # 调用AI
        response = await self.client.chat.completions.create(
            model=settings.ai_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.7,
            max_tokens=500
        )

        return self._parse_response(response.choices[0].message.content)
"""
