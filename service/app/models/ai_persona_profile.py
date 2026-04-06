from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer
from sqlalchemy.sql import func

from app.core.database import Base


class AIPersonaProfile(Base):
    """人格训练画像（全局/会话级）"""

    __tablename__ = "ai_persona_profiles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    persona_id = Column(Integer, ForeignKey("ai_personas.id"), nullable=False, index=True)
    contact_id = Column(Integer, ForeignKey("wechat_users.id"), nullable=True, index=True)
    profile_version = Column(Integer, nullable=False, default=1)
    summary_json = Column(JSON, nullable=False)
    source_message_count = Column(Integer, nullable=False, default=0)
    sample_pairs = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)
