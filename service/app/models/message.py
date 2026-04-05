from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, BigInteger, ForeignKey
from sqlalchemy.sql import func
from app.core.database import Base


class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    wechat_seq = Column(BigInteger, unique=True, nullable=True, index=True)
    wechat_msg_id = Column(BigInteger, nullable=True)
    talker_id = Column(Integer, ForeignKey("wechat_users.id"), nullable=False, index=True)
    talker_wxid = Column(String(255), nullable=False)
    is_chatroom = Column(Boolean, default=False, nullable=False)
    sender_wxid = Column(String(255), nullable=True)
    sender_name = Column(String(255), nullable=True)
    is_self = Column(Boolean, default=False, nullable=False)
    msg_type = Column(Integer, nullable=False)
    sub_type = Column(Integer, default=0, nullable=False)
    content = Column(Text, nullable=True)
    is_read = Column(Boolean, default=False, nullable=False)
    is_recommended = Column(Boolean, default=False, nullable=False)
    msg_time = Column(DateTime, nullable=False, index=True)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
