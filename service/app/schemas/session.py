from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


class SessionResponse(BaseModel):
    """会话响应模型"""
    id: int
    user_name: str
    user_type: str  # contact / chatroom
    nick_name: Optional[str] = None
    remark: Optional[str] = None
    level: Optional[str] = None  # A/B/C/D
    last_msg_time: Optional[datetime] = None
    last_msg_content: Optional[str] = None
    unread_count: int = 0
    is_starred: bool = False

    class Config:
        from_attributes = True


class SessionListResponse(BaseModel):
    """会话列表响应"""
    items: List[SessionResponse]
    total: int


class SessionSyncResponse(BaseModel):
    """同步响应"""
    synced_count: int
    sessions: List[dict]
