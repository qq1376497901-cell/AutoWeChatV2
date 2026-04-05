from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from sqlalchemy.sql import func
from app.core.database import Base


class ChatroomMember(Base):
    __tablename__ = "chatroom_members"

    id = Column(Integer, primary_key=True, autoincrement=True)
    chatroom_id = Column(Integer, ForeignKey("wechat_users.id"), nullable=False, index=True)
    user_wxid = Column(String(255), nullable=False)
    display_name = Column(String(255), nullable=True)
    joined_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
