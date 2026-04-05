from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, JSON
from sqlalchemy.sql import func
from app.core.database import Base


class AIPersona(Base):
    """AI人格配置表"""
    __tablename__ = "ai_personas"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False)
    icon = Column(String(10), nullable=True, default="🎯")
    description = Column(Text, nullable=False)
    tone_examples = Column(JSON, nullable=True)  # ["语气示例1", "语气示例2"]
    do_list = Column(JSON, nullable=True)  # ["应该做1", "应该做2"]
    dont_list = Column(JSON, nullable=True)  # ["不应该做1", "不应该做2"]
    is_preset = Column(Boolean, default=False, nullable=False)  # 是否预设人格
    is_active = Column(Boolean, default=False, nullable=False)  # 是否当前使用
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)
