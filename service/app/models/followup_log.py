from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, Enum, ForeignKey
from sqlalchemy.sql import func
from app.core.database import Base
import enum


class LogType(str, enum.Enum):
    NOTE = "note"
    REMINDER = "reminder"
    CALL = "call"


class FollowupLog(Base):
    __tablename__ = "followup_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("wechat_users.id"), nullable=False)
    log_type = Column(Enum(LogType), nullable=False)
    content = Column(Text, nullable=False)
    reminder_at = Column(DateTime, nullable=True)
    is_reminded = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
