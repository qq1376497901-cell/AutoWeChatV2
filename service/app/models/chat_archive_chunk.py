from sqlalchemy import Column, DateTime, ForeignKey, Integer, JSON, Text
from sqlalchemy.sql import func

from app.core.database import Base


class ChatArchiveChunk(Base):
    __tablename__ = "chat_archive_chunks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    talker_id = Column(Integer, ForeignKey("wechat_users.id"), nullable=False, index=True)
    start_time = Column(DateTime, nullable=False, index=True)
    end_time = Column(DateTime, nullable=False, index=True)
    message_count = Column(Integer, nullable=False, default=0)
    source_msg_start_id = Column(Integer, ForeignKey("messages.id"), nullable=True, index=True)
    source_msg_end_id = Column(Integer, ForeignKey("messages.id"), nullable=True, index=True)
    summary_text = Column(Text, nullable=True)
    summary_json = Column(JSON, nullable=True)
    keywords = Column(JSON, nullable=True)
    version = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)
