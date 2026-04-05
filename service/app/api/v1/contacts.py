from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_
from typing import List, Optional
from datetime import datetime
import httpx

from app.core.chatroom_cache import (
    build_chatroom_name_map,
    clear_chatroom_name_cache,
    set_chatroom_name_map,
)
from app.core.database import get_db
from app.models import WechatUser
from app.schemas.contact import (
    ContactResponse,
    ContactListResponse,
    ContactUpdate
)
from app.wechat.client import WechatAPIClient

router = APIRouter(tags=["contacts"])


@router.get("", response_model=ContactListResponse)
async def get_contacts(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: Optional[str] = None,
    level: Optional[str] = None,
    is_starred: Optional[bool] = None,
    sort_by: str = Query("updated_at", pattern="^(level|last_msg_time|unread_count|created_at|updated_at)$"),
    sort_order: str = Query("desc", pattern="^(asc|desc)$"),
    db: AsyncSession = Depends(get_db)
):
    query = select(WechatUser).where(WechatUser.user_type == "contact")

    if keyword:
        query = query.where(
            or_(
                WechatUser.nick_name.contains(keyword),
                WechatUser.remark.contains(keyword),
                WechatUser.user_name.contains(keyword)
            )
        )

    if level:
        query = query.where(WechatUser.level == level)

    if is_starred is not None:
        query = query.where(WechatUser.is_starred == is_starred)

    count_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_query)

    # 排序
    sort_column = getattr(WechatUser, sort_by, WechatUser.updated_at)
    if sort_order == "desc":
        query = query.order_by(sort_column.desc().nullslast())
    else:
        query = query.order_by(sort_column.asc().nullsfirst())

    query = query.offset((page - 1) * page_size).limit(page_size)

    result = await db.execute(query)
    contacts = result.scalars().all()

    return ContactListResponse(
        items=contacts,
        total=total,
        page=page,
        page_size=page_size
    )


@router.get("/{contact_id}", response_model=ContactResponse)
async def get_contact(contact_id: int, db: AsyncSession = Depends(get_db)):
    query = select(WechatUser).where(
        WechatUser.id == contact_id,
        WechatUser.user_type == "contact"
    )
    result = await db.execute(query)
    contact = result.scalar_one_or_none()

    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")

    return contact


@router.put("/{contact_id}", response_model=ContactResponse)
async def update_contact(
    contact_id: int,
    contact_update: ContactUpdate,
    db: AsyncSession = Depends(get_db)
):
    query = select(WechatUser).where(
        WechatUser.id == contact_id,
        WechatUser.user_type == "contact"
    )
    result = await db.execute(query)
    contact = result.scalar_one_or_none()

    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")

    update_data = contact_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(contact, field, value)

    contact.updated_at = datetime.now()
    await db.commit()
    await db.refresh(contact)

    return contact


@router.patch("/{contact_id}/star")
async def toggle_contact_star(
    contact_id: int,
    db: AsyncSession = Depends(get_db)
):
    contact = await db.get(WechatUser, contact_id)
    if not contact or contact.user_type != "contact":
        raise HTTPException(status_code=404, detail="Contact not found")

    contact.is_starred = not contact.is_starred
    contact.updated_at = datetime.now()
    await db.commit()
    return {"id": contact_id, "is_starred": contact.is_starred}


@router.post("/sync")
async def sync_contacts(db: AsyncSession = Depends(get_db)):
    client = WechatAPIClient()
    try:
        wechat_contacts = await client.get_contacts()
    except httpx.ConnectError:
        raise HTTPException(
            status_code=503,
            detail="无法连接到微信API服务，请确保微信客户端及相关服务已启动 (127.0.0.1:5030)"
        )
    except httpx.HTTPStatusError as e:
        raise HTTPException(
            status_code=e.response.status_code,
            detail=f"微信API服务错误: {e.response.text}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"同步联系人失败: {str(e)}"
        )

    synced_count = 0
    for wc in wechat_contacts:
        query = select(WechatUser).where(WechatUser.user_name == wc["userName"])
        result = await db.execute(query)
        existing = result.scalar_one_or_none()

        if existing:
            existing.nick_name = wc.get("nickName")
            existing.alias = wc.get("alias")
            existing.remark = wc.get("remark")
            existing.is_friend = wc.get("isFriend")
            existing.updated_at = datetime.now()
        else:
            new_contact = WechatUser(
                user_name=wc["userName"],
                user_type="contact",
                nick_name=wc.get("nickName"),
                alias=wc.get("alias"),
                remark=wc.get("remark"),
                is_friend=wc.get("isFriend"),
                level="C",
                is_starred=False,
                unread_count=0
            )
            db.add(new_contact)
        synced_count += 1

    await db.commit()

    # 联系人同步后刷新群名缓存，避免会话接口使用旧群名
    clear_chatroom_name_cache()
    try:
        chatrooms = await client.get_chatrooms()
        mapping = build_chatroom_name_map(chatrooms)
        if mapping:
            set_chatroom_name_map(mapping)
    except Exception:
        # 不阻塞联系人同步结果
        pass

    return {"synced_count": synced_count, "contacts": wechat_contacts}
