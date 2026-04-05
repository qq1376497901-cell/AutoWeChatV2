from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_, case
from typing import Optional
from datetime import datetime, timedelta
import httpx

from app.core.database import get_db
from app.models import WechatUser, Message
from app.schemas.session import (
    SessionResponse,
    SessionListResponse,
    SessionSyncResponse
)
from app.schemas.ai import SessionAIStatusResponse
from app.wechat.client import WechatAPIClient
from app.services import ChatStatsService

router = APIRouter(tags=["sessions"])


@router.get("", response_model=SessionListResponse)
async def get_sessions(
    keyword: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """获取会话列表（从数据库）

    排序规则：
    1. 星标优先 (is_starred DESC)
    2. 等级排序 (A > B > C > D)
    3. 消息时间倒序
    """
    # 等级排序映射：A=1, B=2, C=3, D=4, 其他=5
    level_order = case(
        (WechatUser.level == 'A', 1),
        (WechatUser.level == 'B', 2),
        (WechatUser.level == 'C', 3),
        (WechatUser.level == 'D', 4),
        else_=5
    )

    query = select(WechatUser).where(
        or_(
            WechatUser.last_msg_time.isnot(None),
            WechatUser.unread_count > 0
        )
    ).order_by(
        WechatUser.is_starred.desc(),           # 星标优先
        level_order.asc(),                       # 等级排序
        WechatUser.last_msg_time.desc().nullslast()  # 消息时间倒序
    )

    if keyword:
        query = query.where(
            or_(
                WechatUser.nick_name.contains(keyword),
                WechatUser.remark.contains(keyword),
                WechatUser.user_name.contains(keyword)
            )
        )

    count_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_query)

    result = await db.execute(query)
    sessions = result.scalars().all()

    return SessionListResponse(
        items=[SessionResponse.model_validate(s) for s in sessions],
        total=total or 0
    )


@router.post("/sync", response_model=SessionSyncResponse)
async def sync_sessions(db: AsyncSession = Depends(get_db)):
    """同步会话（调用微信 API）"""
    client = WechatAPIClient()

    try:
        wechat_sessions = await client.get_sessions()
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
            detail=f"同步会话失败: {str(e)}"
        )

    synced_count = 0
    for ws in wechat_sessions:
        user_name = ws.get("userName")
        if not user_name:
            continue

        # 判断是群聊还是联系人
        is_chatroom = user_name.endswith("@chatroom")

        # 查找现有记录
        query = select(WechatUser).where(WechatUser.user_name == user_name)
        result = await db.execute(query)
        existing = result.scalar_one_or_none()

        # 解析时间
        last_msg_time = None
        if ws.get("nTime"):
            try:
                # 尝试解析 ISO 格式时间
                last_msg_time = datetime.fromisoformat(ws["nTime"].replace("+08:00", ""))
            except (ValueError, TypeError):
                pass

        if existing:
            # 更新现有记录
            existing.nick_name = ws.get("nickName") or existing.nick_name
            existing.last_msg_time = last_msg_time
            existing.last_msg_content = ws.get("content")
            existing.updated_at = datetime.now()
        else:
            # 创建新记录
            new_session = WechatUser(
                user_name=user_name,
                user_type="chatroom" if is_chatroom else "contact",
                nick_name=ws.get("nickName"),
                last_msg_time=last_msg_time,
                last_msg_content=ws.get("content"),
                unread_count=0,
                is_starred=False,
                level="C"
            )
            db.add(new_session)

        synced_count += 1

    await db.commit()
    return SessionSyncResponse(
        synced_count=synced_count,
        sessions=wechat_sessions
    )


@router.post("/incremental-sync")
async def incremental_sync_sessions(
    db: AsyncSession = Depends(get_db)
):
    """增量同步会话和消息（只同步有变化的）"""
    client = WechatAPIClient()

    try:
        # 1. 获取微信最新会话列表
        wechat_sessions = await client.get_sessions()
    except httpx.ConnectError:
        raise HTTPException(
            status_code=503,
            detail="无法连接到微信API服务"
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"同步失败: {str(e)}"
        )

    # 2. 获取数据库中的会话（用户名 -> 最后消息时间映射）
    db_query = select(WechatUser).where(
        WechatUser.last_msg_time.isnot(None)
    )
    db_result = await db.execute(db_query)
    db_sessions = {s.user_name: s for s in db_result.scalars().all()}

    # 3. 找出有新消息的会话
    sessions_with_new_msgs = []
    for ws in wechat_sessions:
        user_name = ws.get("userName")
        if not user_name:
            continue

        # 解析微信会话的最后消息时间
        wechat_msg_time = None
        if ws.get("nTime"):
            try:
                wechat_msg_time = datetime.fromisoformat(ws["nTime"].replace("+08:00", ""))
            except (ValueError, TypeError):
                continue

        if not wechat_msg_time:
            continue

        # 比较数据库中的最后消息时间
        db_session = db_sessions.get(user_name)
        if db_session:
            # 如果微信的消息时间比数据库新，说明有新消息
            if db_session.last_msg_time and wechat_msg_time > db_session.last_msg_time:
                sessions_with_new_msgs.append({
                    "user_name": user_name,
                    "db_session": db_session,
                    "wechat_session": ws,
                    "last_msg_time": wechat_msg_time
                })
            # 更新会话信息
            db_session.nick_name = ws.get("nickName") or db_session.nick_name
            db_session.last_msg_time = wechat_msg_time
            db_session.last_msg_content = ws.get("content")
            db_session.updated_at = datetime.now()
        else:
            # 新会话，创建记录
            is_chatroom = user_name.endswith("@chatroom")
            new_session = WechatUser(
                user_name=user_name,
                user_type="chatroom" if is_chatroom else "contact",
                nick_name=ws.get("nickName"),
                last_msg_time=wechat_msg_time,
                last_msg_content=ws.get("content"),
                unread_count=0,
                is_starred=False,
                level="C"
            )
            db.add(new_session)
            sessions_with_new_msgs.append({
                "user_name": user_name,
                "db_session": new_session,
                "wechat_session": ws,
                "last_msg_time": wechat_msg_time
            })

    await db.commit()

    # 4. 对有新消息的会话，增量同步消息（从上次同步时间前5分钟开始）
    synced_messages = 0
    for item in sessions_with_new_msgs:
        db_session = item["db_session"]

        # 计算增量同步的时间范围：从上次消息时间前5分钟到当前
        if db_session.last_msg_time:
            # 获取该会话在数据库中最新的消息时间
            msg_query = select(func.max(Message.msg_time)).where(
                Message.talker_id == db_session.id
            )
            last_db_msg_time = await db.scalar(msg_query)

            if last_db_msg_time:
                # 从最后消息时间前5分钟开始同步
                sync_start = last_db_msg_time - timedelta(minutes=5)
            else:
                # 没有消息记录，同步最近1天
                sync_start = datetime.now() - timedelta(days=1)
        else:
            sync_start = datetime.now() - timedelta(days=1)

        try:
            # 调用消息同步
            chatlog = await client.get_chatlog(
                talker=db_session.user_name,
                time_start=sync_start,
                time_end=datetime.now(),
                limit=200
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

                # 创建消息记录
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
                    msg_time=msg_time
                )
                db.add(new_msg)
                synced_messages += 1

        except Exception as e:
            print(f"增量同步消息失败 {db_session.user_name}: {e}")
            continue

    await db.commit()

    return {
        "sessions_updated": len(sessions_with_new_msgs),
        "messages_synced": synced_messages,
        "has_new_messages": len(sessions_with_new_msgs) > 0
    }


@router.get("/ai-status", response_model=SessionAIStatusResponse)
async def get_session_ai_status(
    keyword: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """获取会话列表的AI状态（含推荐标识和简要统计）"""
    # 先获取会话列表
    level_order = case(
        (WechatUser.level == 'A', 1),
        (WechatUser.level == 'B', 2),
        (WechatUser.level == 'C', 3),
        (WechatUser.level == 'D', 4),
        else_=5
    )

    query = select(WechatUser).where(
        or_(
            WechatUser.last_msg_time.isnot(None),
            WechatUser.unread_count > 0
        )
    ).order_by(
        WechatUser.is_starred.desc(),
        level_order.asc(),
        WechatUser.last_msg_time.desc().nullslast()
    )

    if keyword:
        query = query.where(
            or_(
                WechatUser.nick_name.contains(keyword),
                WechatUser.remark.contains(keyword),
                WechatUser.user_name.contains(keyword)
            )
        )

    result = await db.execute(query)
    sessions = list(result.scalars().all())

    # 获取AI状态
    service = ChatStatsService(db)
    ai_status_list = await service.get_session_ai_status(sessions)

    return SessionAIStatusResponse(items=ai_status_list)
