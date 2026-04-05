from pydantic import BaseModel
from typing import Optional, List, Any
from datetime import datetime


class MessageResponse(BaseModel):
    """消息响应模型"""
    id: int
    wechat_seq: Optional[int] = None
    talker_wxid: str
    sender_wxid: Optional[str] = None
    sender_name: Optional[str] = None
    is_self: bool
    msg_type: int
    content: Optional[str] = None
    msg_time: datetime
    is_read: bool = False

    class Config:
        from_attributes = True


class MessageListResponse(BaseModel):
    """消息列表响应"""
    items: List[MessageResponse]
    total: int
    has_more: bool = False


class MessageSyncRequest(BaseModel):
    """消息同步请求"""
    talker_wxid: str
    time_start: Optional[str] = None  # YYYY-MM-DD
    time_end: Optional[str] = None    # YYYY-MM-DD
    limit: int = 100


class MessageSyncResponse(BaseModel):
    """消息同步响应"""
    synced_count: int
    messages: List[Any]
