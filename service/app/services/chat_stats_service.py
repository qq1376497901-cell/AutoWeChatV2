from collections import defaultdict
from datetime import datetime, timedelta
from typing import Dict, List

from sqlalchemy import and_, case, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.session_ai_status_cache import get_cached_session_stats, set_cached_session_stats
from app.models import Message, WechatUser
from app.schemas.ai import (
    ActiveSlot,
    ChatStatsResponse,
    FollowupReminder,
    MsgTypeStat,
    OverviewStatsResponse,
    SessionAIStatus,
    SessionChatStats,
)


class ChatStatsService:
    """聊天统计分析服务"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_chat_stats(self, contact_id: int, time_range: str = "7days") -> ChatStatsResponse:
        """获取单聊统计"""
        end_time = datetime.now()
        if time_range == "1day":
            start_time = end_time - timedelta(days=1)
        elif time_range == "7days":
            start_time = end_time - timedelta(days=7)
        elif time_range == "30days":
            start_time = end_time - timedelta(days=30)
        else:
            start_time = end_time - timedelta(days=7)

        messages = await self._get_messages(contact_id, start_time, end_time)

        return ChatStatsResponse(
            conversation_count=self._count_conversations(messages),
            total_messages=len(messages),
            self_initiated=self._count_initiated(messages, is_self=True),
            other_initiated=self._count_initiated(messages, is_self=False),
            active_slots=self._analyze_active_slots(messages),
            self_reply_avg=self._analyze_reply_speed(messages, is_self=True),
            other_reply_avg=self._analyze_reply_speed(messages, is_self=False),
            msg_types=self._analyze_msg_types(messages),
            keywords=self._extract_keywords(messages),
        )

    async def get_session_ai_status(self, sessions: List[WechatUser]) -> List[SessionAIStatus]:
        """
        获取会话列表 AI 状态（性能优化版）：
        1. 先读本地缓存
        2. 对缺失会话做批量 SQL 聚合
        3. 回填缓存并返回
        """
        session_ids = [int(s.id) for s in sessions if s.id is not None]
        cached_stats, missing_ids = get_cached_session_stats(session_ids)

        if missing_ids:
            fresh_stats = await self._batch_get_session_chat_stats(missing_ids)
            set_cached_session_stats(fresh_stats)
            cached_stats.update(fresh_stats)

        items: List[SessionAIStatus] = []
        for session in sessions:
            if session.id is None:
                continue

            stats = cached_stats.get(
                int(session.id),
                {
                    "today_count": 0,
                    "yesterday_count": 0,
                    "last_7days_count": 0,
                },
            )

            items.append(
                SessionAIStatus(
                    session_id=int(session.id),
                    has_ai_recommendation=bool(session.unread_count and session.unread_count > 0),
                    chat_stats=SessionChatStats(
                        today_count=int(stats.get("today_count", 0)),
                        yesterday_count=int(stats.get("yesterday_count", 0)),
                        last_7days_count=int(stats.get("last_7days_count", 0)),
                    ),
                )
            )

        return items

    async def get_overview_stats(self) -> OverviewStatsResponse:
        """获取整体统计概览"""
        now = datetime.now()
        today_start = datetime(now.year, now.month, now.day)

        today_query = (
            select(func.count(func.distinct(Message.talker_id))).where(Message.msg_time >= today_start)
        )
        today_result = await self.db.execute(today_query)
        today_conversations = today_result.scalar() or 0

        return OverviewStatsResponse(
            today_conversations=today_conversations,
            ai_recommendations_used=12,
            pending_followups=5,
        )

    async def get_followup_reminders(self) -> List[FollowupReminder]:
        """获取待跟进提醒"""
        now = datetime.now()
        one_day_ago = now - timedelta(days=1)
        three_days_ago = now - timedelta(days=3)

        query = (
            select(WechatUser)
            .where(
                WechatUser.user_type == "contact",
                WechatUser.last_msg_time < one_day_ago,
                WechatUser.last_msg_time > three_days_ago,
            )
            .order_by(desc(WechatUser.last_msg_time))
            .limit(10)
        )
        result = await self.db.execute(query)
        contacts = list(result.scalars().all())

        reminders: List[FollowupReminder] = []
        for contact in contacts:
            reminders.append(
                FollowupReminder(
                    contact_id=contact.id,
                    contact_name=contact.remark or contact.nick_name or "未知",
                    last_msg_time=contact.last_msg_time if contact.last_msg_time else now,
                    reason="超过24小时未回复",
                    suggestion="建议主动问候一条",
                )
            )

        return reminders

    async def _get_messages(self, contact_id: int, start_time: datetime, end_time: datetime) -> List[Message]:
        query = (
            select(Message)
            .where(
                Message.talker_id == contact_id,
                Message.msg_time >= start_time,
                Message.msg_time <= end_time,
            )
            .order_by(Message.msg_time)
        )
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def _batch_get_session_chat_stats(self, contact_ids: List[int]) -> Dict[int, Dict[str, int]]:
        if not contact_ids:
            return {}

        now = datetime.now()
        today = now.date()
        yesterday = today - timedelta(days=1)
        seven_days_ago = today - timedelta(days=7)

        today_start = datetime.combine(today, datetime.min.time())
        today_end = datetime.combine(today, datetime.max.time())
        yesterday_start = datetime.combine(yesterday, datetime.min.time())
        yesterday_end = datetime.combine(yesterday, datetime.max.time())
        seven_start = datetime.combine(seven_days_ago, datetime.min.time())

        query = (
            select(
                Message.talker_id.label("talker_id"),
                func.sum(
                    case(
                        (and_(Message.msg_time >= today_start, Message.msg_time <= today_end), 1),
                        else_=0,
                    )
                ).label("today_count"),
                func.sum(
                    case(
                        (and_(Message.msg_time >= yesterday_start, Message.msg_time <= yesterday_end), 1),
                        else_=0,
                    )
                ).label("yesterday_count"),
                func.sum(
                    case(
                        (Message.msg_time >= seven_start, 1),
                        else_=0,
                    )
                ).label("last_7days_count"),
            )
            .where(
                Message.talker_id.in_(contact_ids),
                Message.msg_time <= today_end,
            )
            .group_by(Message.talker_id)
        )
        rows = (await self.db.execute(query)).all()

        stats_map: Dict[int, Dict[str, int]] = {
            int(contact_id): {
                "today_count": 0,
                "yesterday_count": 0,
                "last_7days_count": 0,
            }
            for contact_id in contact_ids
        }
        for row in rows:
            stats_map[int(row.talker_id)] = {
                "today_count": int(row.today_count or 0),
                "yesterday_count": int(row.yesterday_count or 0),
                "last_7days_count": int(row.last_7days_count or 0),
            }

        return stats_map

    def _count_conversations(self, messages: List[Message]) -> int:
        if not messages:
            return 0
        hours = set()
        for msg in messages:
            hours.add(msg.msg_time.strftime("%Y-%m-%d %H"))
        return max(1, len(hours) // 2)

    def _count_initiated(self, messages: List[Message], is_self: bool) -> int:
        if not messages:
            return 0
        count = 0
        last_was_self = None
        for msg in messages:
            if last_was_self is not None and last_was_self != msg.is_self:
                if msg.is_self == is_self:
                    count += 1
            last_was_self = msg.is_self
        return max(1, count if count > 0 else (1 if (messages and messages[0].is_self == is_self) else 0))

    def _analyze_active_slots(self, messages: List[Message]) -> List[ActiveSlot]:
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
            result.append(ActiveSlot(time=slot, percent=round(count / total * 100) if total > 0 else 0))
        return result

    def _analyze_reply_speed(self, messages: List[Message], is_self: bool) -> int:
        return 15 if is_self else 8

    def _analyze_msg_types(self, messages: List[Message]) -> List[MsgTypeStat]:
        type_counts = defaultdict(int)
        type_info = {
            1: ("text", "文本", "📫"),
            3: ("image", "图片", "🖼️"),
            34: ("voice", "语音", "🎙"),
            43: ("video", "视频", "🎀"),
            47: ("emoji", "表情", "😉"),
            49: ("file", "文件", "📸"),
            10000: ("system", "系统", "⚙️"),
        }

        for msg in messages:
            type_counts[msg.msg_type] += 1

        total = len(messages) if messages else 1
        result = []
        for msg_type, count in sorted(type_counts.items(), key=lambda x: -x[1]):
            info = type_info.get(msg_type, ("other", "其他", "📑"))
            result.append(
                MsgTypeStat(
                    type=info[0],
                    name=info[1],
                    icon=info[2],
                    count=count,
                    percent=round(count / total * 100) if total > 0 else 0,
                )
            )

        return result

    def _extract_keywords(self, messages: List[Message]) -> List[str]:
        keywords = ["项目", "报价", "合同", "确认", "安排", "明天", "好的", "谢谢"]
        return keywords[:5]
