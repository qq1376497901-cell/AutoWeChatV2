from sqlalchemy import Column, DateTime, ForeignKey, Integer, JSON, String
from sqlalchemy.sql import func

from app.core.database import Base


class ChatArchiveMemory(Base):
    __tablename__ = "chat_archive_memories"

    id = Column(Integer, primary_key=True, autoincrement=True)
    talker_id = Column(Integer, ForeignKey("wechat_users.id"), nullable=False, index=True)
    period_type = Column(String(20), nullable=False, default="all")
    period_start = Column(DateTime, nullable=False, index=True)
    period_end = Column(DateTime, nullable=False, index=True)
    memory_json = Column(JSON, nullable=True)
    chunk_ids = Column(JSON, nullable=True)
    version = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)
