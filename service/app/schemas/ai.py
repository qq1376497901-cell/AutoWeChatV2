from datetime import datetime
from typing import Dict, List, Optional

from pydantic import BaseModel


# ============== AI推荐相关 ==============

class RecommendationRequest(BaseModel):
    """生成推荐请求"""
    contact_id: int
    style: Optional[str] = "friendly"  # formal/friendly/concise/humorous
    custom_prompt: Optional[str] = None
    context_count: Optional[int] = 10
    mode: Optional[str] = "recommend"  # recommend/semi_auto/auto
    candidate_count: Optional[int] = 3
    need_scores: Optional[bool] = True
    preview_only: Optional[bool] = True


class RecommendationCandidate(BaseModel):
    """推荐候选（统一推荐/代聊结构）"""
    id: Optional[int] = None
    text: str
    style_score: Optional[float] = None
    sendability_score: Optional[float] = None
    risk_level: Optional[str] = None
    risk_tags: Optional[List[str]] = None


class RecommendationResponse(BaseModel):
    """生成推荐响应"""
    recommendations: List[str]
    candidates: Optional[List[RecommendationCandidate]] = None
    mode: str = "recommend"
    needs_human_confirm: Optional[bool] = None
    auto_sent: Optional[bool] = None
    model: str
    usage: Dict[str, int]
    recommendation_ids: Optional[List[int]] = None


class AcceptRecommendationRequest(BaseModel):
    """采纳推荐请求"""
    selected_index: int
    send_now: Optional[bool] = False
    edited_text: Optional[str] = None
    dry_run: Optional[bool] = False


class RecommendationModeUpdateRequest(BaseModel):
    """推荐/代聊模式配置请求"""
    contact_id: Optional[int] = None
    mode: str = "recommend"  # recommend/semi_auto/auto
    enabled: bool = True
    confidence_threshold: Optional[float] = 0.85
    cooldown_seconds: Optional[int] = 120
    allow_auto_send: Optional[bool] = False


class RecommendationModeResponse(BaseModel):
    """推荐/代聊模式配置响应"""
    contact_id: Optional[int] = None
    mode: str = "recommend"
    enabled: bool = True
    confidence_threshold: float = 0.85
    cooldown_seconds: int = 120
    allow_auto_send: bool = False
    source: str = "default"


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
