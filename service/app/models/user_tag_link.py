from sqlalchemy import Column, Integer, DateTime, ForeignKey
from sqlalchemy.sql import func
from app.core.database import Base


class UserTagLink(Base):
    __tablename__ = "user_tag_links"

    user_id = Column(Integer, ForeignKey("wechat_users.id"), primary_key=True)
    tag_id = Column(Integer, ForeignKey("tags.id"), primary_key=True)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
