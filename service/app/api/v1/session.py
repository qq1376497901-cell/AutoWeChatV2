from datetime import datetime, timedelta
from typing import Dict, List, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.chatroom_cache import (
    build_chatroom_name_map,
    get_chatroom_name_map,
    set_chatroom_name_map,
)
from app.core.database import get_db
from app.core.session_ai_status_cache import bump_session_stats_by_message
from app.models import Message, WechatUser
from app.schemas.ai import SessionAIStatusResponse
from app.schemas.session import SessionListResponse, SessionResponse, SessionSyncResponse
from app.services import ChatStatsService
from app.wechat.client import WechatAPIClient

router = APIRouter(tags=["sessions"])


def _level_order_expr():
    return case(
        (WechatUser.level == "A", 1),
        (WechatUser.level == "B", 2),
        (WechatUser.level == "C", 3),
        (WechatUser.level == "D", 4),
        else_=5,
    )


def _parse_wechat_time(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("+08:00", ""))
    except (ValueError, TypeError):
        return None


async def _load_chatroom_name_map(client: WechatAPIClient) -> Dict[str, str]:
    """
    从微信 chatroom 接口加载群昵称映射（user_name -> nick_name）。
    """
    try:
        chatrooms = await client.get_chatrooms()
    except Exception:
        return {}

    return build_chatroom_name_map(chatrooms)


async def _get_chatroom_name_map_with_cache(client: WechatAPIClient, chatroom_user_names: List[str]) -> Dict[str, str]:
    """
    优先使用本地缓存；缓存过期或缺失目标 user_name 时刷新一次。
    """
    cached_map, expired = get_chatroom_name_map()
    missing_user_names = [u for u in chatroom_user_names if u not in cached_map]

    if expired or missing_user_names:
        fresh_map = await _load_chatroom_name_map(client)
        if fresh_map:
            set_chatroom_name_map(fresh_map)
            return fresh_map

    return cached_map


@router.get("", response_model=SessionListResponse)
async def get_sessions(
    keyword: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    level_order = _level_order_expr()

    query = (
        select(WechatUser)
        .where(or_(WechatUser.last_msg_time.isnot(None), WechatUser.unread_count > 0))
        .order_by(
            WechatUser.is_starred.desc(),
            level_order.asc(),
            WechatUser.last_msg_time.desc().nullslast(),
        )
    )

    if keyword:
        query = query.where(
            or_(
                WechatUser.nick_name.contains(keyword),
                WechatUser.remark.contains(keyword),
                WechatUser.user_name.contains(keyword),
            )
        )

    count_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_query)

    result = await db.execute(query)
    sessions = result.scalars().all()

    return SessionListResponse(
        items=[SessionResponse.model_validate(s) for s in sessions],
        total=total or 0,
    )


@router.post("/sync", response_model=SessionSyncResponse)
async def sync_sessions(db: AsyncSession = Depends(get_db)):
    client = WechatAPIClient()

    try:
        wechat_sessions = await client.get_sessions()
    except httpx.ConnectError:
        raise HTTPException(
            status_code=503,
            detail="无法连接到微信API服务，请确认服务已启动 (127.0.0.1:5030)",
        )
    except httpx.HTTPStatusError as e:
        raise HTTPException(
            status_code=e.response.status_code,
            detail=f"微信API服务错误: {e.response.text}",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"同步会话失败: {str(e)}")

    chatroom_user_names = [
        ws.get("userName")
        for ws in wechat_sessions
        if isinstance(ws.get("userName"), str) and ws.get("userName").endswith("@chatroom")
    ]
    chatroom_name_map = await _get_chatroom_name_map_with_cache(client, chatroom_user_names)

    synced_count = 0
    for ws in wechat_sessions:
        user_name = ws.get("userName")
        if not user_name:
            continue

        is_chatroom = user_name.endswith("@chatroom")
        resolved_nick_name = ws.get("nickName")
        if is_chatroom:
            resolved_nick_name = chatroom_name_map.get(user_name) or resolved_nick_name

        query = select(WechatUser).where(WechatUser.user_name == user_name)
        result = await db.execute(query)
        existing = result.scalar_one_or_none()

        last_msg_time = _parse_wechat_time(ws.get("nTime"))
        last_msg_content = ws.get("content")

        if existing:
            existing.nick_name = resolved_nick_name or existing.nick_name
            if last_msg_time:
                existing.last_msg_time = last_msg_time
            if last_msg_content is not None:
                existing.last_msg_content = last_msg_content
            existing.updated_at = datetime.now()
        else:
            new_session = WechatUser(
                user_name=user_name,
                user_type="chatroom" if is_chatroom else "contact",
                nick_name=resolved_nick_name,
                last_msg_time=last_msg_time,
                last_msg_content=last_msg_content,
                unread_count=0,
                is_starred=False,
                level="C",
            )
            db.add(new_session)

        synced_count += 1

    await db.commit()
    return SessionSyncResponse(synced_count=synced_count, sessions=wechat_sessions)


@router.post("/incremental-sync")
async def incremental_sync_sessions(db: AsyncSession = Depends(get_db)):
    """
    增量同步会话：
    1) 判断最新消息是否变化（时间或内容）
    2) 对变化会话自动补拉最近1小时消息
    """
    client = WechatAPIClient()

    try:
        wechat_sessions = await client.get_sessions()
    except httpx.ConnectError:
        raise HTTPException(status_code=503, detail="无法连接到微信API服务")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"同步失败: {str(e)}")

    chatroom_user_names = [
        ws.get("userName")
        for ws in wechat_sessions
        if isinstance(ws.get("userName"), str) and ws.get("userName").endswith("@chatroom")
    ]
    chatroom_name_map = await _get_chatroom_name_map_with_cache(client, chatroom_user_names)

    now = datetime.now()
    one_hour_ago = now - timedelta(hours=1)

    db_result = await db.execute(select(WechatUser))
    db_sessions = {s.user_name: s for s in db_result.scalars().all()}

    changed_sessions: List[WechatUser] = []

    for ws in wechat_sessions:
        user_name = ws.get("userName")
        if not user_name:
            continue

        is_chatroom = user_name.endswith("@chatroom")
        resolved_nick_name = ws.get("nickName")
        if is_chatroom:
            resolved_nick_name = chatroom_name_map.get(user_name) or resolved_nick_name

        wechat_msg_time = _parse_wechat_time(ws.get("nTime"))
        wechat_msg_content = ws.get("content")

        db_session = db_sessions.get(user_name)
        if db_session:
            old_time = db_session.last_msg_time
            old_content = db_session.last_msg_content or ""
            new_content = wechat_msg_content or ""

            latest_changed = False
            if wechat_msg_time and old_time:
                latest_changed = wechat_msg_time != old_time
            elif wechat_msg_time and not old_time:
                latest_changed = True

            if new_content != old_content:
                latest_changed = True

            if latest_changed:
                changed_sessions.append(db_session)

            db_session.nick_name = resolved_nick_name or db_session.nick_name
            if wechat_msg_time:
                db_session.last_msg_time = wechat_msg_time
            if wechat_msg_content is not None:
                db_session.last_msg_content = wechat_msg_content
            db_session.updated_at = now
        else:
            new_session = WechatUser(
                user_name=user_name,
                user_type="chatroom" if is_chatroom else "contact",
                nick_name=resolved_nick_name,
                last_msg_time=wechat_msg_time,
                last_msg_content=wechat_msg_content,
                unread_count=0,
                is_starred=False,
                level="C",
            )
            db.add(new_session)
            changed_sessions.append(new_session)

    await db.flush()
    await db.commit()

    synced_messages = 0
    updated_session_ids: List[int] = []
    updated_user_names: List[str] = []

    for db_session in changed_sessions:
        if db_session.id:
            updated_session_ids.append(db_session.id)
        updated_user_names.append(db_session.user_name)

        try:
            chatlog = await client.get_chatlog(
                talker=db_session.user_name,
                time_start=one_hour_ago,
                time_end=now,
                limit=500,
            )

            for msg in chatlog:
                wechat_seq = msg.get("seq") or msg.get("id")
                if not wechat_seq:
                    continue

                exists_result = await db.execute(
                    select(Message).where(Message.wechat_seq == wechat_seq)
                )
                if exists_result.scalar_one_or_none():
                    continue

                msg_time = _parse_wechat_time(msg.get("time"))
                if not msg_time or msg_time < one_hour_ago:
                    continue

                new_msg = Message(
                    wechat_seq=wechat_seq,
                    wechat_msg_id=msg.get("id"),
                    talker_id=db_session.id,
                    talker_wxid=msg.get("talker", db_session.user_name),
                    is_chatroom=msg.get("isChatRoom", False),
                    sender_wxid=msg.get("sender"),
                    sender_name=msg.get("senderName"),
                    is_self=msg.get("isSelf", False),
                    msg_type=msg.get("type", 1),
                    sub_type=msg.get("subType", 0),
                    content=msg.get("content"),
                    is_read=msg.get("isSelf", False),
                    msg_time=msg_time,
                )
                db.add(new_msg)
                bump_session_stats_by_message(db_session.id, msg_time)
                synced_messages += 1

        except Exception as e:
            print(f"incremental sync message failed {db_session.user_name}: {e}")
            continue

    await db.commit()

    return {
        "sessions_updated": len(changed_sessions),
        "messages_synced": synced_messages,
        "has_new_messages": len(changed_sessions) > 0,
        "updated_session_ids": list(dict.fromkeys(updated_session_ids)),
        "updated_user_names": list(dict.fromkeys(updated_user_names)),
    }


@router.get("/ai-status", response_model=SessionAIStatusResponse)
async def get_session_ai_status(
    keyword: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    level_order = _level_order_expr()

    query = (
        select(WechatUser)
        .where(or_(WechatUser.last_msg_time.isnot(None), WechatUser.unread_count > 0))
        .order_by(
            WechatUser.is_starred.desc(),
            level_order.asc(),
            WechatUser.last_msg_time.desc().nullslast(),
        )
    )

    if keyword:
        query = query.where(
            or_(
                WechatUser.nick_name.contains(keyword),
                WechatUser.remark.contains(keyword),
                WechatUser.user_name.contains(keyword),
            )
        )

    result = await db.execute(query)
    sessions = list(result.scalars().all())

    service = ChatStatsService(db)
    ai_status_list = await service.get_session_ai_status(sessions)
    return SessionAIStatusResponse(items=ai_status_list)
