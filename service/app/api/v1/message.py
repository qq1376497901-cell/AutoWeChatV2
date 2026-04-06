from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_, and_
from sqlalchemy.orm import selectinload
from typing import Optional
from datetime import datetime, timedelta
import httpx

from app.core.database import get_db
from app.core.session_ai_status_cache import bump_session_stats_by_message
from app.models import WechatUser, Message
from app.schemas.message import (
    MessageResponse,
    MessageListResponse,
    MessageSyncRequest,
    MessageSyncResponse
)
from app.wechat.client import WechatAPIClient

router = APIRouter(tags=["messages"])


@router.get("/{talker_id}", response_model=MessageListResponse)
async def get_messages(
    talker_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=10000),
    db: AsyncSession = Depends(get_db)
):
    """获取与指定联系人的消息列表"""
    # 查询消息总数
    count_query = select(func.count()).select_from(Message).where(
        Message.talker_id == talker_id
    )
    total = await db.scalar(count_query)

    # 分页查询消息
    query = select(Message).where(
        Message.talker_id == talker_id
    ).order_by(Message.msg_time.desc()).offset(
        (page - 1) * page_size
    ).limit(page_size)

    result = await db.execute(query)
    messages = result.scalars().all()

    return MessageListResponse(
        items=[MessageResponse.model_validate(m) for m in messages],
        total=total or 0,
        has_more=(page * page_size) < (total or 0)
    )


@router.post("/sync", response_model=MessageSyncResponse)
async def sync_messages(
    request: MessageSyncRequest,
    db: AsyncSession = Depends(get_db)
):
    """同步消息（调用微信 API）"""
    import logging
    logger = logging.getLogger(__name__)
    logger.info(f"Sync messages request: talker={request.talker_wxid}, time_start={request.time_start}, time_end={request.time_end}")

    # 查找联系人
    query = select(WechatUser).where(WechatUser.user_name == request.talker_wxid)
    result = await db.execute(query)
    contact = result.scalar_one_or_none()

    if not contact:
        raise HTTPException(status_code=404, detail="联系人不存在")

    # 设置时间范围
    if request.time_end:
        time_end = datetime.strptime(request.time_end, "%Y-%m-%d")
    else:
        time_end = datetime.now()

    if request.time_start:
        time_start = datetime.strptime(request.time_start, "%Y-%m-%d")
    else:
        # 默认同步最近7天
        time_start = time_end - timedelta(days=7)

    logger.info(f"Calculated time range: {time_start} to {time_end}")

    client = WechatAPIClient()

    try:
        chatlog = await client.get_chatlog(
            talker=request.talker_wxid,
            time_start=time_start,
            time_end=time_end,
            limit=request.limit
        )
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
            detail=f"同步消息失败: {str(e)}"
        )

    synced_count = 0
    for msg in chatlog:
        wechat_seq = msg.get("seq") or msg.get("id")
        if not wechat_seq:
            continue

        # 检查消息是否已存在
        existing_query = select(Message).where(Message.wechat_seq == wechat_seq)
        existing_result = await db.execute(existing_query)
        if existing_result.scalar_one_or_none():
            continue

        # 解析消息时间
        msg_time = None
        if msg.get("time"):
            try:
                # 处理 ISO 格式时间
                time_str = msg["time"].replace("+08:00", "")
                msg_time = datetime.fromisoformat(time_str)
            except (ValueError, TypeError):
                pass

        if not msg_time:
            continue

        # 创建消息记录
        new_msg = Message(
            wechat_seq=wechat_seq,
            wechat_msg_id=msg.get("id"),
            talker_id=contact.id,
            talker_wxid=msg.get("talker", request.talker_wxid),
            is_chatroom=msg.get("isChatRoom", False),
            sender_wxid=msg.get("sender"),
            sender_name=msg.get("senderName"),
            is_self=msg.get("isSelf", False),
            msg_type=msg.get("type", 1),
            sub_type=msg.get("subType", 0),
            content=msg.get("content"),
            is_read=msg.get("isSelf", False),  # 自己发的消息标记为已读
            msg_time=msg_time
        )
        db.add(new_msg)
        bump_session_stats_by_message(contact.id, msg_time)
        synced_count += 1

    await db.commit()

    return MessageSyncResponse(
        synced_count=synced_count,
        messages=chatlog  # 返回所有同步的消息
    )


@router.post("/sync-all")
async def sync_all_recent_messages(
    days: int = Query(7, ge=1, le=30),
    db: AsyncSession = Depends(get_db)
):
    """同步所有会话的最近消息"""
    # 获取所有有会话的联系人
    query = select(WechatUser).where(
        WechatUser.last_msg_time.isnot(None)
    ).order_by(WechatUser.last_msg_time.desc()).limit(50)  # 限制只同步最近的50个会话

    result = await db.execute(query)
    contacts = result.scalars().all()

    client = WechatAPIClient()
    time_end = datetime.now()
    time_start = time_end - timedelta(days=days)

    total_synced = 0
    errors = []

    for contact in contacts:
        try:
            chatlog = await client.get_chatlog(
                talker=contact.user_name,
                time_start=time_start,
                time_end=time_end,
                limit=100
            )

            for msg in chatlog:
                wechat_seq = msg.get("seq") or msg.get("id")
                if not wechat_seq:
                    continue

                # 检查消息是否已存在
                existing_query = select(Message).where(Message.wechat_seq == wechat_seq)
                existing_result = await db.execute(existing_query)
                if existing_result.scalar_one_or_none():
                    continue

                # 解析消息时间
                msg_time = None
                if msg.get("time"):
                    try:
                        time_str = msg["time"].replace("+08:00", "")
                        msg_time = datetime.fromisoformat(time_str)
                    except (ValueError, TypeError):
                        pass

                if not msg_time:
                    continue

                new_msg = Message(
                    wechat_seq=wechat_seq,
                    wechat_msg_id=msg.get("id"),
                    talker_id=contact.id,
                    talker_wxid=msg.get("talker", contact.user_name),
                    is_chatroom=msg.get("isChatRoom", False),
                    sender_wxid=msg.get("sender"),
                    sender_name=msg.get("senderName"),
                    is_self=msg.get("isSelf", False),
                    msg_type=msg.get("type", 1),
                    sub_type=msg.get("subType", 0),
                    content=msg.get("content"),
                    is_read=msg.get("isSelf", False),
                    msg_time=msg_time
                )
                db.add(new_msg)
                bump_session_stats_by_message(contact.id, msg_time)
                total_synced += 1

        except Exception as e:
            errors.append(f"{contact.nick_name or contact.user_name}: {str(e)}")
            continue

    await db.commit()

    return {
        "synced_count": total_synced,
        "contacts_synced": len(contacts) - len(errors),
        "errors": errors
    }
