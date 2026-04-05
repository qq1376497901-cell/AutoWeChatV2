from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models import WechatUser
from app.schemas.ai import (
    AcceptRecommendationRequest,
    ChatStatsResponse,
    FollowupRemindersResponse,
    OverviewStatsResponse,
    RecommendationRequest,
    RecommendationResponse,
)
from app.services import AIRecommendService, ChatStatsService

router = APIRouter(tags=["AI"])


@router.post("/recommendations", response_model=RecommendationResponse)
async def generate_recommendations(
    request: RecommendationRequest,
    db: AsyncSession = Depends(get_db),
):
    """生成 AI 回复推荐"""
    contact = await db.get(WechatUser, request.contact_id)
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")

    service = AIRecommendService(db)
    try:
        result = await service.generate_recommendations(
            contact_id=request.contact_id,
            style=request.style,
            custom_prompt=request.custom_prompt,
            context_count=request.context_count,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"生成推荐失败: {exc}")

    return RecommendationResponse(
        recommendations=result.recommendations,
        model=result.model,
        usage=result.usage,
        recommendation_ids=result.recommendation_ids,
    )


@router.post("/recommendations/{recommendation_id}/accept")
async def accept_recommendation(
    recommendation_id: int,
    request: AcceptRecommendationRequest,
    db: AsyncSession = Depends(get_db),
):
    """记录采纳的推荐"""
    service = AIRecommendService(db)
    try:
        return await service.accept_recommendation(
            recommendation_id=recommendation_id,
            selected_index=request.selected_index,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"记录采纳失败: {exc}")


@router.get("/chat-stats/{contact_id}", response_model=ChatStatsResponse)
async def get_chat_stats(
    contact_id: int,
    time_range: str = "7days",
    db: AsyncSession = Depends(get_db),
):
    """获取单聊统计数据"""
    contact = await db.get(WechatUser, contact_id)
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")

    service = ChatStatsService(db)
    return await service.get_chat_stats(contact_id, time_range)


@router.get("/overview-stats", response_model=OverviewStatsResponse)
async def get_overview_stats(
    db: AsyncSession = Depends(get_db),
):
    """获取整体统计概览"""
    service = ChatStatsService(db)
    return await service.get_overview_stats()


@router.get("/followup-reminders", response_model=FollowupRemindersResponse)
async def get_followup_reminders(
    db: AsyncSession = Depends(get_db),
):
    """获取待跟进提醒列表"""
    service = ChatStatsService(db)
    reminders = await service.get_followup_reminders()
    return FollowupRemindersResponse(items=reminders)
