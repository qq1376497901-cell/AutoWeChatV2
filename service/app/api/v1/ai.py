from typing import List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models import AIRecommendationMode, WechatUser
from app.schemas.ai import (
    AcceptRecommendationRequest,
    ChatStatsResponse,
    FollowupRemindersResponse,
    OverviewStatsResponse,
    RecommendationCandidate,
    RecommendationModeResponse,
    RecommendationModeUpdateRequest,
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
    """统一推荐/代聊候选生成"""
    contact = await db.get(WechatUser, request.contact_id)
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")

    mode_setting = await _resolve_recommend_mode(db, request.contact_id)
    explicit_mode = _normalize_mode(request.mode)
    mode_to_use = explicit_mode or mode_setting.mode
    if not mode_setting.enabled:
        mode_to_use = "recommend"

    service = AIRecommendService(db)
    try:
        result = await service.generate_recommendations(
            contact_id=request.contact_id,
            style=request.style or "friendly",
            custom_prompt=request.custom_prompt,
            context_count=request.context_count or 10,
            mode=mode_to_use,
            candidate_count=request.candidate_count or 3,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"生成推荐失败: {exc}")

    candidates = _build_candidates(
        texts=result.recommendations,
        recommendation_ids=result.recommendation_ids,
        need_scores=bool(request.need_scores if request.need_scores is not None else True),
    )

    auto_sent = False
    needs_human_confirm = mode_to_use in {"semi_auto", "auto"}
    if mode_to_use == "auto":
        auto_sent = _should_auto_send(
            candidates=candidates,
            preview_only=bool(request.preview_only if request.preview_only is not None else True),
            allow_auto_send=bool(mode_setting.allow_auto_send),
            threshold=float(mode_setting.confidence_threshold),
        )
        needs_human_confirm = not auto_sent

    return RecommendationResponse(
        recommendations=[item.text for item in candidates],
        candidates=candidates,
        mode=mode_to_use,
        needs_human_confirm=needs_human_confirm,
        auto_sent=auto_sent,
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
    """记录采纳的推荐，支持半自动确认发送参数"""
    service = AIRecommendService(db)
    try:
        return await service.accept_recommendation(
            recommendation_id=recommendation_id,
            selected_index=request.selected_index,
            send_now=bool(request.send_now),
            edited_text=request.edited_text,
            dry_run=bool(request.dry_run),
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"记录采纳失败: {exc}")


@router.post("/recommendations/mode", response_model=RecommendationModeResponse)
async def set_recommendation_mode(
    request: RecommendationModeUpdateRequest,
    db: AsyncSession = Depends(get_db),
):
    """设置会话级/全局推荐模式"""
    mode_value = _normalize_mode(request.mode) or "recommend"

    contact_id = request.contact_id
    if contact_id is not None:
        contact = await db.get(WechatUser, contact_id)
        if not contact:
            raise HTTPException(status_code=404, detail="Contact not found")

    query = select(AIRecommendationMode)
    if contact_id is None:
        query = query.where(AIRecommendationMode.contact_id.is_(None))
    else:
        query = query.where(AIRecommendationMode.contact_id == contact_id)
    query = query.order_by(AIRecommendationMode.updated_at.desc(), AIRecommendationMode.id.desc()).limit(1)

    row = (await db.execute(query)).scalar_one_or_none()
    if row is None:
        row = AIRecommendationMode(
            contact_id=contact_id,
            mode=mode_value,
            enabled=bool(request.enabled),
            confidence_threshold=float(request.confidence_threshold if request.confidence_threshold is not None else 0.85),
            cooldown_seconds=int(request.cooldown_seconds if request.cooldown_seconds is not None else 120),
            allow_auto_send=bool(request.allow_auto_send),
        )
        db.add(row)
        await db.flush()
    else:
        row.mode = mode_value
        row.enabled = bool(request.enabled)
        row.confidence_threshold = float(request.confidence_threshold if request.confidence_threshold is not None else row.confidence_threshold)
        row.cooldown_seconds = int(request.cooldown_seconds if request.cooldown_seconds is not None else row.cooldown_seconds)
        row.allow_auto_send = bool(request.allow_auto_send)

    await db.commit()
    return RecommendationModeResponse(
        contact_id=row.contact_id,
        mode=row.mode,
        enabled=bool(row.enabled),
        confidence_threshold=float(row.confidence_threshold),
        cooldown_seconds=int(row.cooldown_seconds),
        allow_auto_send=bool(row.allow_auto_send),
        source="contact" if row.contact_id is not None else "global",
    )


@router.get("/recommendations/mode", response_model=RecommendationModeResponse)
async def get_recommendation_mode(
    contact_id: Optional[int] = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    """获取会话级/全局推荐模式"""
    if contact_id is not None:
        contact = await db.get(WechatUser, contact_id)
        if not contact:
            raise HTTPException(status_code=404, detail="Contact not found")

    return await _resolve_recommend_mode(db, contact_id)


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


def _normalize_mode(mode: Optional[str]) -> Optional[str]:
    if mode is None:
        return None
    value = mode.strip().lower()
    if value in {"recommend", "semi_auto", "auto"}:
        return value
    return None


async def _resolve_recommend_mode(db: AsyncSession, contact_id: Optional[int]) -> RecommendationModeResponse:
    if contact_id is not None:
        contact_query = (
            select(AIRecommendationMode)
            .where(AIRecommendationMode.contact_id == contact_id)
            .order_by(AIRecommendationMode.updated_at.desc(), AIRecommendationMode.id.desc())
            .limit(1)
        )
        contact_row = (await db.execute(contact_query)).scalar_one_or_none()
        if contact_row:
            return RecommendationModeResponse(
                contact_id=contact_row.contact_id,
                mode=contact_row.mode,
                enabled=bool(contact_row.enabled),
                confidence_threshold=float(contact_row.confidence_threshold),
                cooldown_seconds=int(contact_row.cooldown_seconds),
                allow_auto_send=bool(contact_row.allow_auto_send),
                source="contact",
            )

    global_query = (
        select(AIRecommendationMode)
        .where(AIRecommendationMode.contact_id.is_(None))
        .order_by(AIRecommendationMode.updated_at.desc(), AIRecommendationMode.id.desc())
        .limit(1)
    )
    global_row = (await db.execute(global_query)).scalar_one_or_none()
    if global_row:
        return RecommendationModeResponse(
            contact_id=contact_id,
            mode=global_row.mode,
            enabled=bool(global_row.enabled),
            confidence_threshold=float(global_row.confidence_threshold),
            cooldown_seconds=int(global_row.cooldown_seconds),
            allow_auto_send=bool(global_row.allow_auto_send),
            source="global",
        )

    return RecommendationModeResponse(
        contact_id=contact_id,
        mode="recommend",
        enabled=True,
        confidence_threshold=0.85,
        cooldown_seconds=120,
        allow_auto_send=False,
        source="default",
    )


def _build_candidates(
    texts: List[str],
    recommendation_ids: Optional[List[int]],
    need_scores: bool,
) -> List[RecommendationCandidate]:
    rec_ids = recommendation_ids or []
    candidates: List[RecommendationCandidate] = []
    for idx, text in enumerate(texts):
        risk_level, risk_tags = _detect_risk(text)
        style_score = _calc_style_score(text) if need_scores else None
        sendability_score = _calc_sendability_score(text, risk_level) if need_scores else None
        candidates.append(
            RecommendationCandidate(
                id=rec_ids[idx] if idx < len(rec_ids) else None,
                text=text,
                style_score=style_score,
                sendability_score=sendability_score,
                risk_level=risk_level if need_scores else None,
                risk_tags=risk_tags if need_scores else None,
            )
        )
    return candidates


def _calc_style_score(text: str) -> float:
    length = len((text or "").strip())
    if length <= 0:
        return 0.0
    # 中间长度更接近聊天风格
    score = 1.0 - abs(length - 24) / 40.0
    return round(max(0.0, min(1.0, score)), 2)


def _calc_sendability_score(text: str, risk_level: str) -> float:
    base = 0.92
    length = len((text or "").strip())
    if length > 80:
        base -= 0.25
    if length < 4:
        base -= 0.2
    if risk_level == "medium":
        base -= 0.2
    elif risk_level == "high":
        base -= 0.45
    return round(max(0.0, min(1.0, base)), 2)


def _detect_risk(text: str) -> Tuple[str, List[str]]:
    content = (text or "").lower()
    tags: List[str] = []
    keyword_map = {
        "money": ["转账", "打款", "收款", "汇款", "金额"],
        "account": ["账号", "密码", "验证码", "身份证", "银行卡"],
        "contract": ["合同", "协议", "盖章", "法务"],
        "privacy": ["住址", "手机号", "隐私", "个人信息"],
    }
    for tag, words in keyword_map.items():
        if any(word in content for word in words):
            tags.append(tag)

    if len(tags) >= 2:
        return "high", tags
    if len(tags) == 1:
        return "medium", tags
    return "low", tags


def _should_auto_send(
    candidates: List[RecommendationCandidate],
    preview_only: bool,
    allow_auto_send: bool,
    threshold: float,
) -> bool:
    if preview_only or not allow_auto_send or not candidates:
        return False

    first = candidates[0]
    if first.risk_level not in {None, "low"}:
        return False

    score = float(first.sendability_score or 0.0)
    return score >= float(threshold)
