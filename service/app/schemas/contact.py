from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


class ContactBase(BaseModel):
    user_name: str
    nick_name: Optional[str] = None
    alias: Optional[str] = None
    remark: Optional[str] = None
    is_friend: Optional[bool] = None


class ContactCreate(ContactBase):
    pass


class ContactUpdate(BaseModel):
    nick_name: Optional[str] = None
    remark: Optional[str] = None
    level: Optional[str] = None
    description: Optional[str] = None
    is_starred: Optional[bool] = None


class ContactResponse(ContactBase):
    id: int
    user_type: str
    level: Optional[str] = None
    description: Optional[str] = None
    is_starred: bool
    last_msg_time: Optional[datetime] = None
    last_msg_content: Optional[str] = None
    unread_count: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ContactListResponse(BaseModel):
    items: List[ContactResponse]
    total: int
    page: int
    page_size: int
