from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, Float, Enum
from sqlalchemy.sql import func
from app.core.database import Base
import enum


class AIProvider(str, enum.Enum):
    OPENAI = "openai"
    DEEPSEEK = "deepseek"
    CLAUDE = "claude"
    DOUBAO = "doubao"
    QWEN = "qwen"
    LOCAL = "local"
    CUSTOM = "custom"


class AIConfig(Base):
    __tablename__ = "ai_configs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False)
    provider = Column(Enum(AIProvider), nullable=False, default=AIProvider.DOUBAO)
    base_url = Column(String(500), nullable=False)
    api_key = Column(String(500), nullable=False)
    model = Column(String(100), nullable=False)
    temperature = Column(Float, default=0.7, nullable=False)
    max_tokens = Column(Integer, default=2000, nullable=False)
    timeout = Column(Integer, default=30, nullable=False)
    system_prompt = Column(Text, nullable=True)
    is_active = Column(Boolean, default=False, nullable=False)
    last_test_at = Column(DateTime, nullable=True)
    last_test_result = Column(String(50), nullable=True)  # success/failed
    total_calls = Column(Integer, default=0, nullable=False)
    total_tokens = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)
