from sqlalchemy import Column, Integer, String, Text, DateTime, Enum, ForeignKey
from sqlalchemy.sql import func
from app.core.database import Base
import enum


class SyncType(str, enum.Enum):
    CONTACT = "contact"
    CHATROOM = "chatroom"
    MESSAGE = "message"
    SESSION = "session"
    CONVERSATION_INIT = "conversation_init"
    CONVERSATION_SYNC = "conversation_sync"


class TaskSubType(str, enum.Enum):
    INIT = "init"
    SYNC = "sync"


class SyncStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"


class SyncRecord(Base):
    __tablename__ = "sync_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    task_id = Column(String(100), unique=True, nullable=False, index=True)
    sync_type = Column(Enum(SyncType), nullable=False)
    task_sub_type = Column(Enum(TaskSubType), nullable=True)
    target_user_id = Column(Integer, ForeignKey("wechat_users.id"), nullable=True, index=True)
    status = Column(Enum(SyncStatus), nullable=False)
    time_start = Column(DateTime, nullable=True)
    time_end = Column(DateTime, nullable=True)
    start_at = Column(DateTime, nullable=True)
    end_at = Column(DateTime, nullable=True)
    total_count = Column(Integer, default=0, nullable=False)
    item_count = Column(Integer, default=0, nullable=False)
    error_msg = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
