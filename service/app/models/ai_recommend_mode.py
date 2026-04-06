from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.sql import func

from app.core.database import Base


class AIRecommendationMode(Base):
    """推荐/代聊模式配置（全局或会话级）"""

    __tablename__ = "ai_recommend_modes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    contact_id = Column(Integer, ForeignKey("wechat_users.id"), nullable=True, index=True)
    mode = Column(String(20), nullable=False, default="recommend")  # recommend/semi_auto/auto
    enabled = Column(Boolean, nullable=False, default=True)
    confidence_threshold = Column(Float, nullable=False, default=0.85)
    cooldown_seconds = Column(Integer, nullable=False, default=120)
    allow_auto_send = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)
