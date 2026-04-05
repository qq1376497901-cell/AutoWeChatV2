from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.sql import func

from app.core.database import Base


class ChatArchiveKeyword(Base):
    __tablename__ = "chat_archive_keywords"

    id = Column(Integer, primary_key=True, autoincrement=True)
    talker_id = Column(Integer, ForeignKey("wechat_users.id"), nullable=False, index=True)
    chunk_id = Column(Integer, ForeignKey("chat_archive_chunks.id"), nullable=True, index=True)
    memory_id = Column(Integer, ForeignKey("chat_archive_memories.id"), nullable=True, index=True)
    keyword = Column(String(128), nullable=False, index=True)
    normalized_keyword = Column(String(128), nullable=False, index=True)
    weight = Column(Float, nullable=False, default=1.0)
    last_seen_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
