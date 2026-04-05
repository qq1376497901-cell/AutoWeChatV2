from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime, date


# ============== AI推荐相关 ==============

class RecommendationRequest(BaseModel):
    """生成推荐请求"""
    contact_id: int
    style: Optional[str] = "friendly"  # formal/friendly/concise/humorous
    custom_prompt: Optional[str] = None
    context_count: Optional[int] = 10


class RecommendationResponse(BaseModel):
    """生成推荐响应"""
    recommendations: List[str]
    model: str
    usage: Dict[str, int]
    recommendation_ids: Optional[List[int]] = None


class AcceptRecommendationRequest(BaseModel):
    """采纳推荐请求"""
    selected_index: int


# ============== 聊天统计相关 ==============

class ActiveSlot(BaseModel):
    """活跃时段"""
    time: str
    percent: int


class MsgTypeStat(BaseModel):
    """消息类型统计"""
    type: str
    name: str
    icon: str
    count: int
    percent: int


class ChatStatsResponse(BaseModel):
    """聊天统计响应"""
    conversation_count: int
    total_messages: int
    self_initiated: int
    other_initiated: int
    active_slots: List[ActiveSlot]
    self_reply_avg: Optional[int] = None
    other_reply_avg: Optional[int] = None
    msg_types: List[MsgTypeStat]
    keywords: List[str]


class SessionChatStats(BaseModel):
    """会话列表中的简要统计"""
    today_count: int
    yesterday_count: int
    last_7days_count: int


class SessionAIStatus(BaseModel):
    """会话AI状态"""
    session_id: int
    has_ai_recommendation: bool
    chat_stats: SessionChatStats


class SessionAIStatusResponse(BaseModel):
    """会话AI状态列表响应"""
    items: List[SessionAIStatus]


# ============== 整体统计相关 ==============

class OverviewStatsResponse(BaseModel):
    """整体统计概览"""
    today_conversations: int
    ai_recommendations_used: int
    pending_followups: int


class FollowupReminder(BaseModel):
    """待跟进提醒"""
    contact_id: int
    contact_name: str
    last_msg_time: datetime
    reason: str
    suggestion: str


class FollowupRemindersResponse(BaseModel):
    """待跟进提醒列表响应"""
    items: List[FollowupReminder]
