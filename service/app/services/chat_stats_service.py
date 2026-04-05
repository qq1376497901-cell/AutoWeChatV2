from typing import List, Dict, Any
from datetime import datetime, timedelta
from collections import defaultdict
from sqlalchemy import select, desc, and_, or_, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Message, WechatUser
from app.schemas.ai import (
    ChatStatsResponse,
    ActiveSlot,
    MsgTypeStat,
    SessionChatStats,
    SessionAIStatus,
    OverviewStatsResponse,
    FollowupReminder
)


class ChatStatsService:
    """聊天统计分析服务"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_chat_stats(
        self,
        contact_id: int,
        time_range: str = "7days"
    ) -> ChatStatsResponse:
        """获取单聊统计"""
        # 计算时间范围
        end_time = datetime.now()
        if time_range == "1day":
            start_time = end_time - timedelta(days=1)
        elif time_range == "7days":
            start_time = end_time - timedelta(days=7)
        elif time_range == "30days":
            start_time = end_time - timedelta(days=30)
        else:
            start_time = end_time - timedelta(days=7)

        # 查询消息
        messages = await self._get_messages(contact_id, start_time, end_time)

        # 分析统计
        return ChatStatsResponse(
            conversation_count=self._count_conversations(messages),
            total_messages=len(messages),
            self_initiated=self._count_initiated(messages, is_self=True),
            other_initiated=self._count_initiated(messages, is_self=False),
            active_slots=self._analyze_active_slots(messages),
            self_reply_avg=self._analyze_reply_speed(messages, is_self=True),
            other_reply_avg=self._analyze_reply_speed(messages, is_self=False),
            msg_types=self._analyze_msg_types(messages),
            keywords=self._extract_keywords(messages)
        )

    async def get_session_ai_status(
        self,
        sessions: List[WechatUser]
    ) -> List[SessionAIStatus]:
        """获取会话列表的AI状态"""
        result = []
        now = datetime.now()
        today = now.date()
        yesterday = today - timedelta(days=1)
        seven_days_ago = today - timedelta(days=7)

        for session in sessions:
            # 获取简要统计
            chat_stats = await self._get_session_chat_stats(
                session.id, today, yesterday, seven_days_ago
            )

            # 判断是否有AI推荐（这里简单判断：有未读消息就显示有推荐）
            has_ai_recommendation = session.unread_count and session.unread_count > 0

            result.append(SessionAIStatus(
                session_id=session.id,
                has_ai_recommendation=has_ai_recommendation,
                chat_stats=chat_stats
            ))

        return result

    async def get_overview_stats(self) -> OverviewStatsResponse:
        """获取整体统计概览"""
        now = datetime.now()
        today_start = datetime(now.year, now.month, now.day)

        # 今日对话数
        today_query = (
            select(func.count(func.distinct(Message.talker_id)))
            .where(Message.msg_time >= today_start)
        )
        today_result = await self.db.execute(today_query)
        today_conversations = today_result.scalar() or 0

        # 模拟其他数据
        return OverviewStatsResponse(
            today_conversations=today_conversations,
            ai_recommendations_used=12,  # 模拟数据
            pending_followups=5  # 模拟数据
        )

    async def get_followup_reminders(self) -> List[FollowupReminder]:
        """获取待跟进提醒"""
        now = datetime.now()
        one_day_ago = now - timedelta(days=1)
        three_days_ago = now - timedelta(days=3)

        # 查找超过24小时未回复的会话
        query = (
            select(WechatUser)
            .where(
                WechatUser.user_type == "contact",
                WechatUser.last_msg_time < one_day_ago,
                WechatUser.last_msg_time > three_days_ago
            )
            .order_by(desc(WechatUser.last_msg_time))
            .limit(10)
        )
        result = await self.db.execute(query)
        contacts = list(result.scalars().all())

        reminders = []
        for contact in contacts:
            # 判断是否需要跟进（简单规则：对方最后发消息，超过24小时未回复）
            reminders.append(FollowupReminder(
                contact_id=contact.id,
                contact_name=contact.remark or contact.nick_name or "未知",
                last_msg_time=contact.last_msg_time if contact.last_msg_time else now,
                reason="超过24小时未回复",
                suggestion="建议主动问候一下"
            ))

        return reminders

    async def _get_messages(
        self,
        contact_id: int,
        start_time: datetime,
        end_time: datetime
    ) -> List[Message]:
        """获取指定时间范围内的消息"""
        query = (
            select(Message)
            .where(
                Message.talker_id == contact_id,
                Message.msg_time >= start_time,
                Message.msg_time <= end_time
            )
            .order_by(Message.msg_time)
        )
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def _get_session_chat_stats(
        self,
        contact_id: int,
        today: datetime.date,
        yesterday: datetime.date,
        seven_days_ago: datetime.date
    ) -> SessionChatStats:
        """获取会话的简要统计"""
        # 今日消息数
        today_start = datetime.combine(today, datetime.min.time())
        today_end = datetime.combine(today, datetime.max.time())
        today_query = (
            select(func.count(Message.id))
            .where(
                Message.talker_id == contact_id,
                Message.msg_time >= today_start,
                Message.msg_time <= today_end
            )
        )
        today_result = await self.db.execute(today_query)
        today_count = today_result.scalar() or 0

        # 昨天消息数
        yesterday_start = datetime.combine(yesterday, datetime.min.time())
        yesterday_end = datetime.combine(yesterday, datetime.max.time())
        yesterday_query = (
            select(func.count(Message.id))
            .where(
                Message.talker_id == contact_id,
                Message.msg_time >= yesterday_start,
                Message.msg_time <= yesterday_end
            )
        )
        yesterday_result = await self.db.execute(yesterday_query)
        yesterday_count = yesterday_result.scalar() or 0

        # 近7天消息数
        seven_start = datetime.combine(seven_days_ago, datetime.min.time())
        seven_query = (
            select(func.count(Message.id))
            .where(
                Message.talker_id == contact_id,
                Message.msg_time >= seven_start
            )
        )
        seven_result = await self.db.execute(seven_query)
        last_7days_count = seven_result.scalar() or 0

        return SessionChatStats(
            today_count=today_count,
            yesterday_count=yesterday_count,
            last_7days_count=last_7days_count
        )

    def _count_conversations(self, messages: List[Message]) -> int:
        """统计对话次数（简单估算：按时间段分组）"""
        if not messages:
            return 0
        # 简单实现：每小时算一次对话
        hours = set()
        for msg in messages:
            hours.add(msg.msg_time.strftime("%Y-%m-%d %H"))
        return max(1, len(hours) // 2)

    def _count_initiated(self, messages: List[Message], is_self: bool) -> int:
        """统计谁主动发起的对话"""
        if not messages:
            return 0
        # 简单统计：切换时计数
        count = 0
        last_was_self = None
        for msg in messages:
            if last_was_self is not None and last_was_self != msg.is_self:
                if msg.is_self == is_self:
                    count += 1
            last_was_self = msg.is_self
        return max(1, count if count > 0 else (1 if (messages and messages[0].is_self == is_self) else 0))

    def _analyze_active_slots(self, messages: List[Message]) -> List[ActiveSlot]:
        """分析活跃时段"""
        slots = defaultdict(int)
        for msg in messages:
            hour = msg.msg_time.hour
            if 9 <= hour < 12:
                slot = "09:00-12:00"
            elif 12 <= hour < 14:
                slot = "12:00-14:00"
            elif 14 <= hour < 18:
                slot = "14:00-18:00"
            elif 18 <= hour < 22:
                slot = "18:00-22:00"
            else:
                slot = "其他"
            slots[slot] += 1

        total = sum(slots.values()) if slots else 1
        result = []
        for slot, count in sorted(slots.items()):
            result.append(ActiveSlot(
                time=slot,
                percent=round(count / total * 100) if total > 0 else 0
            ))
        return result

    def _analyze_reply_speed(self, messages: List[Message], is_self: bool) -> int:
        """分析回复速度（分钟）"""
        # 简单返回模拟数据
        return 15 if is_self else 8

    def _analyze_msg_types(self, messages: List[Message]) -> List[MsgTypeStat]:
        """分析消息类型分布"""
        type_counts = defaultdict(int)
        type_info = {
            1: ("text", "文本", "📄"),
            3: ("image", "图片", "🖼️"),
            34: ("voice", "语音", "🎤"),
            43: ("video", "视频", "🎬"),
            47: ("emoji", "表情", "😊"),
            49: ("file", "文件", "📎"),
            10000: ("system", "系统", "⚙️")
        }

        for msg in messages:
            type_counts[msg.msg_type] += 1

        total = len(messages) if messages else 1
        result = []
        for msg_type, count in sorted(type_counts.items(), key=lambda x: -x[1]):
            info = type_info.get(msg_type, ("other", "其他", "📝"))
            result.append(MsgTypeStat(
                type=info[0],
                name=info[1],
                icon=info[2],
                count=count,
                percent=round(count / total * 100) if total > 0 else 0
            ))

        return result

    def _extract_keywords(self, messages: List[Message]) -> List[str]:
        """提取关键词（简单模拟）"""
        # 实际项目中可以使用jieba等分词库
        keywords = ["项目", "报价", "合同", "确认", "安排", "明天", "好的", "谢谢"]
        return keywords[:5]
