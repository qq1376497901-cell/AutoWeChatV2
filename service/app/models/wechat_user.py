from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, Enum
from sqlalchemy.sql import func
from app.core.database import Base
import enum


class UserType(str, enum.Enum):
    CONTACT = "contact"
    CHATROOM = "chatroom"


class Level(str, enum.Enum):
    A = "A"
    B = "B"
    C = "C"
    D = "D"


class WechatUser(Base):
    __tablename__ = "wechat_users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_name = Column(String(255), unique=True, nullable=False, index=True)
    user_type = Column(Enum(UserType), nullable=False, index=True)
    nick_name = Column(String(255), nullable=True)
    alias = Column(String(255), nullable=True)
    remark = Column(String(255), nullable=True)
    is_friend = Column(Boolean, nullable=True)
    level = Column(Enum(Level), default=Level.C, nullable=True)
    description = Column(Text, nullable=True)
    is_starred = Column(Boolean, default=False, nullable=False)
    last_msg_time = Column(DateTime, nullable=True, index=True)
    last_msg_content = Column(String(500), nullable=True)
    unread_count = Column(Integer, default=0, nullable=False)
    owner_wxid = Column(String(255), nullable=True)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)
