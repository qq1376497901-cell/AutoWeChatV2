from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, ForeignKey, Date, JSON
from sqlalchemy.sql import func
from app.core.database import Base


class AIChatStat(Base):
    __tablename__ = "ai_chat_stats"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("wechat_users.id"), nullable=False, index=True)
    stat_date = Column(Date, nullable=False, index=True)
    time_range = Column(String(20), nullable=False)  # 1day/7days/30days
    conversation_count = Column(Integer, default=0, nullable=False)
    total_messages = Column(Integer, default=0, nullable=False)
    self_initiated = Column(Integer, default=0, nullable=False)
    other_initiated = Column(Integer, default=0, nullable=False)
    self_reply_avg = Column(Integer, nullable=True)  # 分钟
    other_reply_avg = Column(Integer, nullable=True)  # 分钟
    active_slots = Column(JSON, nullable=True)
    msg_types = Column(JSON, nullable=True)
    keywords = Column(JSON, nullable=True)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)


class AIRecommendationUsage(Base):
    __tablename__ = "ai_recommendation_usages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("wechat_users.id"), nullable=False, index=True)
    message_id = Column(Integer, ForeignKey("messages.id"), nullable=False)
    style = Column(String(50), nullable=True)
    recommendations = Column(JSON, nullable=True)
    selected_index = Column(Integer, nullable=True)
    is_accepted = Column(Boolean, default=False, nullable=False)
    generated_at = Column(DateTime, server_default=func.now(), nullable=False)
    accepted_at = Column(DateTime, nullable=True)
