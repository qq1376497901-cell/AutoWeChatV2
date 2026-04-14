from datetime import datetime, timedelta
from collections import Counter
import re
from time import perf_counter
from typing import Any, Dict, List, Optional, Tuple

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.ai_recommend_cache import clear_recommendation_cache
from app.core.database import get_db
from app.models.ai_chat_stat import AIRecommendationUsage
from app.models.ai_call_log import AICallLog
from app.models.ai_config import AIConfig
from app.models.ai_persona import AIPersona
from app.models.ai_persona_profile import AIPersonaProfile
from app.models.message import Message
from app.models.wechat_user import WechatUser
from app.schemas.ai_config import (
    AICallLogDeleteResponse,
    AICallLogDetailResponse,
    AICallLogItemResponse,
    AICallLogListResponse,
    AIConfigCreate,
    AIConfigListResponse,
    AIConfigResponse,
    AIConfigUpdate,
    AIModelsRequest,
    AIModelsResponse,
    AIPersonaCorrectionRequest,
    AIPersonaCorrectionResponse,
    AIPersonaCreate,
    AIPersonaListResponse,
    AIPersonaProfileResponse,
    AIPersonaResponse,
    AIPersonaTrainRequest,
    AIPersonaTrainResponse,
    AIPersonaUpdate,
    AITestRequest,
    AITestResult,
    AITrendItem,
    AITrendResponse,
    AIUsageDistribution,
    AIUsageDistributionResponse,
    AIUsageStats,
)
from app.services.ai_call_log_service import new_trace_id, write_ai_call_log

router = APIRouter(tags=["AI配置"])


@router.get("/configs", response_model=AIConfigListResponse)
async def get_configs(db: AsyncSession = Depends(get_db)):
    query = select(AIConfig).order_by(AIConfig.is_active.desc(), AIConfig.created_at.desc())
    result = await db.execute(query)
    configs = list(result.scalars().all())
    return AIConfigListResponse(
        items=[AIConfigResponse.model_validate(config) for config in configs],
        total=len(configs),
    )


@router.get("/configs/{config_id}", response_model=AIConfigResponse)
async def get_config(config_id: int, db: AsyncSession = Depends(get_db)):
    config = await db.get(AIConfig, config_id)
    if not config:
        raise HTTPException(status_code=404, detail="配置不存在")
    return AIConfigResponse.model_validate(config)


@router.post("/configs", response_model=AIConfigResponse)
async def create_config(data: AIConfigCreate, db: AsyncSession = Depends(get_db)):
    # 与前端“保存并激活”一致：创建新配置后默认激活
    await db.execute(update(AIConfig).values(is_active=False))

    config = AIConfig(
        name=data.name,
        provider=data.provider,
        base_url=data.base_url,
        api_key=data.api_key,
        model=data.model,
        temperature=data.temperature,
        max_tokens=data.max_tokens,
        timeout=data.timeout,
        is_active=True,
    )
    db.add(config)
    await db.commit()
    await db.refresh(config)
    return AIConfigResponse.model_validate(config)


@router.put("/configs/{config_id}", response_model=AIConfigResponse)
async def update_config(config_id: int, data: AIConfigUpdate, db: AsyncSession = Depends(get_db)):
    config = await db.get(AIConfig, config_id)
    if not config:
        raise HTTPException(status_code=404, detail="配置不存在")

    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(config, key, value)

    config.updated_at = datetime.now()
    await db.commit()
    await db.refresh(config)
    return AIConfigResponse.model_validate(config)


@router.delete("/configs/{config_id}")
async def delete_config(config_id: int, db: AsyncSession = Depends(get_db)):
    config = await db.get(AIConfig, config_id)
    if not config:
        raise HTTPException(status_code=404, detail="配置不存在")
    if config.is_active:
        raise HTTPException(status_code=400, detail="无法删除当前激活配置")

    await db.delete(config)
    await db.commit()
    return {"success": True}


@router.patch("/configs/{config_id}/activate")
async def activate_config(config_id: int, db: AsyncSession = Depends(get_db)):
    config = await db.get(AIConfig, config_id)
    if not config:
        raise HTTPException(status_code=404, detail="配置不存在")

    await db.execute(update(AIConfig).values(is_active=False))
    config.is_active = True
    await db.commit()
    return {"success": True}


@router.post("/configs/test", response_model=AITestResult)
async def test_connection_new(data: AITestRequest, db: AsyncSession = Depends(get_db)):
    return await _test_ai_connection(
        data.base_url,
        data.api_key,
        data.model,
        db=db,
        scene="config_test",
    )


@router.post("/configs/{config_id}/test", response_model=AITestResult)
async def test_connection_saved(config_id: int, db: AsyncSession = Depends(get_db)):
    config = await db.get(AIConfig, config_id)
    if not config:
        raise HTTPException(status_code=404, detail="配置不存在")

    result = await _test_ai_connection(
        config.base_url,
        config.api_key,
        config.model,
        db=db,
        scene="config_test",
        config_id=int(config.id) if config.id is not None else None,
        provider=_provider_to_str(config.provider),
    )
    config.last_test_at = datetime.now()
    config.last_test_result = "success" if result.success else "failed"
    await db.commit()
    return result


@router.post("/configs/models", response_model=AIModelsResponse)
async def fetch_models(data: AIModelsRequest, db: AsyncSession = Depends(get_db)):
    items = await _fetch_ai_models(
        data.base_url,
        data.api_key,
        db=db,
        scene="fetch_models",
    )
    return AIModelsResponse(items=items)


async def _fetch_ai_models(
    base_url: str,
    api_key: str,
    db: Optional[AsyncSession] = None,
    scene: str = "fetch_models",
    config_id: Optional[int] = None,
    provider: Optional[str] = None,
) -> List[str]:
    base_candidates = _build_base_candidates(base_url)
    errors: List[str] = []
    trace_id = new_trace_id()

    for base in base_candidates:
        url = f"{base}/models"
        try:
            response, request_errors = await _request_with_fallback(
                method="GET",
                url=url,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                db=db,
                scene=scene,
                config_id=config_id,
                provider=provider,
                trace_id=trace_id,
            )
            if response is None:
                errors.append(f"{url} -> {'; '.join(request_errors) if request_errors else 'request_failed'}")
                continue

            if response.status_code == 200:
                payload = response.json()
                data = payload.get("data") if isinstance(payload, dict) else None
                if not isinstance(data, list):
                    errors.append(f"{url} -> invalid_response")
                    continue

                items: List[str] = []
                for item in data:
                    if isinstance(item, dict):
                        model_id = item.get("id")
                        if isinstance(model_id, str) and model_id.strip():
                            items.append(model_id.strip())

                return list(dict.fromkeys(items))

            error_detail = _extract_error_detail(response)

            if response.status_code == 404:
                errors.append(f"{url} -> 404")
                continue

            if response.status_code in (401, 403):
                raise HTTPException(status_code=400, detail=f"获取模型列表失败: {error_detail}")

            errors.append(f"{url} -> {response.status_code}: {error_detail}")
        except httpx.TimeoutException:
            errors.append(f"{url} -> timeout")
        except httpx.ConnectError as exc:
            errors.append(f"{url} -> connect_error: {exc}")
        except HTTPException:
            raise
        except Exception as exc:
            errors.append(f"{url} -> {exc}")

    raise HTTPException(
        status_code=500,
        detail=f"获取模型列表失败: {'; '.join(errors) if errors else '未知网络错误'}",
    )


def _build_base_candidates(base_url: str) -> List[str]:
    base = (base_url or "").strip().rstrip("/")
    if not base:
        return []

    candidates = [base]
    if base.endswith("/v1"):
        candidates.append(base[:-3].rstrip("/"))
    else:
        candidates.append(base + "/v1")

    return list(dict.fromkeys([c for c in candidates if c]))


async def _test_ai_connection(
    base_url: str,
    api_key: str,
    model: str,
    db: Optional[AsyncSession] = None,
    scene: str = "config_test",
    config_id: Optional[int] = None,
    provider: Optional[str] = None,
) -> AITestResult:
    started = perf_counter()
    errors: List[str] = []
    trace_id = new_trace_id()

    for base in _build_base_candidates(base_url):
        url = f"{base}/chat/completions"
        try:
            response, request_errors = await _request_with_fallback(
                method="POST",
                url=url,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json_body={
                    "model": model,
                    "messages": [{"role": "user", "content": "Hello"}],
                    "stream": False,
                    "max_tokens": 10,
                },
                db=db,
                scene=scene,
                config_id=config_id,
                provider=provider,
                model=model,
                trace_id=trace_id,
            )
            if response is None:
                errors.append(f"{url} -> {'; '.join(request_errors) if request_errors else 'request_failed'}")
                continue

            response_time = int((perf_counter() - started) * 1000)

            if response.status_code == 200:
                payload = response.json()
                model_name = payload.get("model") if isinstance(payload, dict) else model
                return AITestResult(
                    success=True,
                    message="连接成功",
                    model_info={"name": model_name or model},
                    response_time=response_time,
                )

            error_detail = _extract_error_detail(response)

            if response.status_code == 404:
                errors.append(f"{url} -> 404")
                continue

            return AITestResult(
                success=False,
                message=f"连接失败: {error_detail}",
                response_time=response_time,
            )
        except httpx.TimeoutException:
            errors.append(f"{url} -> timeout")
        except httpx.ConnectError as exc:
            errors.append(f"{url} -> connect_error: {exc}")
        except Exception as exc:
            errors.append(f"{url} -> {exc}")

    response_time = int((perf_counter() - started) * 1000)
    return AITestResult(
        success=False,
        message=f"连接失败: {'; '.join(errors) if errors else '未知网络错误'}",
        response_time=response_time,
    )


async def _request_with_fallback(
    method: str,
    url: str,
    headers: Dict[str, str],
    json_body: Optional[Dict[str, Any]] = None,
    db: Optional[AsyncSession] = None,
    scene: str = "config_test",
    config_id: Optional[int] = None,
    provider: Optional[str] = None,
    model: Optional[str] = None,
    trace_id: Optional[str] = None,
) -> Tuple[Optional[httpx.Response], List[str]]:
    """
    网络回退顺序：
    1. 默认（读取系统代理）
    2. 强制 IPv4（仍读取系统代理）
    3. 强制 IPv4 + 不读取系统代理
    """
    attempts = [
        {
            "label": "default",
            "kwargs": {"timeout": 30.0, "follow_redirects": True, "trust_env": True},
        },
        {
            "label": "ipv4",
            "kwargs": {
                "timeout": 30.0,
                "follow_redirects": True,
                "trust_env": True,
                "transport": httpx.AsyncHTTPTransport(local_address="0.0.0.0", retries=1),
            },
        },
        {
            "label": "ipv4_no_env",
            "kwargs": {
                "timeout": 30.0,
                "follow_redirects": True,
                "trust_env": False,
                "transport": httpx.AsyncHTTPTransport(local_address="0.0.0.0", retries=1),
            },
        },
    ]

    network_errors: List[str] = []
    use_trace_id = trace_id or new_trace_id()

    for attempt_index, attempt in enumerate(attempts, start=1):
        label = attempt["label"]
        kwargs = attempt["kwargs"]
        started = perf_counter()
        request_headers = {
            **headers,
            "Accept": "application/json",
            "User-Agent": "AutoWeChatV2/ai-config-check",
        }

        try:
            async with httpx.AsyncClient(**kwargs) as client:
                request_kwargs: Dict[str, Any] = {"headers": request_headers}
                if json_body is not None:
                    request_kwargs["json"] = json_body
                response = await client.request(method, url, **request_kwargs)

            await write_ai_call_log(
                db,
                trace_id=use_trace_id,
                scene=scene,
                config_id=config_id,
                provider=provider,
                model=model,
                url=url,
                method=method,
                attempt_label=label,
                attempt_index=attempt_index,
                request_headers_json=request_headers,
                request_body_json=json_body,
                response_status_code=response.status_code,
                response_headers_json=dict(response.headers.items()),
                response_body_text=response.text,
                success=response.status_code < 400,
                error_message=None if response.status_code < 400 else _extract_error_detail(response),
                duration_ms=int((perf_counter() - started) * 1000),
            )
            return response, network_errors
        except httpx.TimeoutException:
            network_errors.append(f"{label}=timeout")
            await write_ai_call_log(
                db,
                trace_id=use_trace_id,
                scene=scene,
                config_id=config_id,
                provider=provider,
                model=model,
                url=url,
                method=method,
                attempt_label=label,
                attempt_index=attempt_index,
                request_headers_json=request_headers,
                request_body_json=json_body,
                response_status_code=None,
                response_headers_json=None,
                response_body_text=None,
                success=False,
                error_message="timeout",
                duration_ms=int((perf_counter() - started) * 1000),
            )
        except httpx.ConnectError as exc:
            network_errors.append(f"{label}=connect_error: {exc}")
            await write_ai_call_log(
                db,
                trace_id=use_trace_id,
                scene=scene,
                config_id=config_id,
                provider=provider,
                model=model,
                url=url,
                method=method,
                attempt_label=label,
                attempt_index=attempt_index,
                request_headers_json=request_headers,
                request_body_json=json_body,
                response_status_code=None,
                response_headers_json=None,
                response_body_text=None,
                success=False,
                error_message=f"connect_error: {exc}",
                duration_ms=int((perf_counter() - started) * 1000),
            )
        except Exception as exc:
            network_errors.append(f"{label}=error: {exc}")
            await write_ai_call_log(
                db,
                trace_id=use_trace_id,
                scene=scene,
                config_id=config_id,
                provider=provider,
                model=model,
                url=url,
                method=method,
                attempt_label=label,
                attempt_index=attempt_index,
                request_headers_json=request_headers,
                request_body_json=json_body,
                response_status_code=None,
                response_headers_json=None,
                response_body_text=None,
                success=False,
                error_message=f"error: {exc}",
                duration_ms=int((perf_counter() - started) * 1000),
            )

    return None, network_errors


def _extract_error_detail(response: httpx.Response) -> str:
    try:
        payload = response.json()
        if isinstance(payload, dict):
            return payload.get("error", {}).get("message") or response.text
    except Exception:
        pass
    return response.text or "未知错误"


def _provider_to_str(provider: Any) -> str:
    if provider is None:
        return ""
    value = getattr(provider, "value", None)
    if isinstance(value, str):
        return value
    if isinstance(provider, str):
        return provider
    return str(provider)


@router.get("/call-logs", response_model=AICallLogListResponse)
async def get_call_logs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    scene: Optional[str] = None,
    success: Optional[bool] = None,
    provider: Optional[str] = None,
    config_id: Optional[int] = None,
    trace_id: Optional[str] = None,
    keyword: Optional[str] = None,
    time_from: Optional[datetime] = None,
    time_to: Optional[datetime] = None,
    db: AsyncSession = Depends(get_db),
):
    conditions = []
    if scene:
        conditions.append(AICallLog.scene == scene.strip())
    if success is not None:
        conditions.append(AICallLog.success.is_(success))
    if provider:
        conditions.append(AICallLog.provider == provider.strip())
    if config_id is not None:
        conditions.append(AICallLog.config_id == config_id)
    if trace_id:
        conditions.append(AICallLog.trace_id == trace_id.strip())
    if time_from:
        conditions.append(AICallLog.created_at >= time_from)
    if time_to:
        conditions.append(AICallLog.created_at <= time_to)
    if keyword and keyword.strip():
        needle = f"%{keyword.strip()}%"
        conditions.append(
            or_(
                AICallLog.url.like(needle),
                AICallLog.model.like(needle),
                AICallLog.error_message.like(needle),
            )
        )

    total_query = select(func.count()).select_from(AICallLog)
    if conditions:
        total_query = total_query.where(*conditions)
    total = int((await db.execute(total_query)).scalar() or 0)

    query = (
        select(AICallLog)
        .order_by(AICallLog.created_at.desc(), AICallLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    if conditions:
        query = query.where(*conditions)

    result = await db.execute(query)
    items = list(result.scalars().all())
    return AICallLogListResponse(
        items=[AICallLogItemResponse.model_validate(item) for item in items],
        total=total,
    )


@router.get("/call-logs/{log_id}", response_model=AICallLogDetailResponse)
async def get_call_log_detail(log_id: int, db: AsyncSession = Depends(get_db)):
    row = await db.get(AICallLog, log_id)
    if not row:
        raise HTTPException(status_code=404, detail="调用记录不存在")
    return AICallLogDetailResponse.model_validate(row)


@router.delete("/call-logs", response_model=AICallLogDeleteResponse)
async def delete_call_logs(
    before: Optional[datetime] = None,
    all: bool = False,
    db: AsyncSession = Depends(get_db),
):
    if not all and before is None:
        raise HTTPException(status_code=400, detail="请传 before，或设置 all=true")

    stmt = delete(AICallLog)
    if not all and before is not None:
        stmt = stmt.where(AICallLog.created_at < before)

    result = await db.execute(stmt)
    await db.commit()
    deleted_count = int(result.rowcount or 0)
    return AICallLogDeleteResponse(success=True, deleted_count=deleted_count)


@router.get("/personas", response_model=AIPersonaListResponse)
async def get_personas(db: AsyncSession = Depends(get_db)):
    preset_query = select(AIPersona).where(AIPersona.is_preset.is_(True)).order_by(AIPersona.id.asc())
    preset_result = await db.execute(preset_query)
    presets = list(preset_result.scalars().all())

    if not presets:
        presets = await _init_preset_personas(db)

    custom_query = select(AIPersona).where(AIPersona.is_preset.is_(False)).order_by(AIPersona.created_at.desc())
    custom_result = await db.execute(custom_query)
    customs = list(custom_result.scalars().all())

    return AIPersonaListResponse(
        presets=[AIPersonaResponse.model_validate(item) for item in presets],
        customs=[AIPersonaResponse.model_validate(item) for item in customs],
    )


async def _init_preset_personas(db: AsyncSession) -> List[AIPersona]:
    preset_data = [
        {
            "name": "专业顾问",
            "icon": "🧑‍💼",
            "description": "正式、专业、有条理",
            "tone_examples": ["您好，关于您的问题，我建议…", "根据您的需求，我推荐…"],
            "do_list": ["保持专业态度", "提供有依据的建议"],
            "dont_list": ["过于口语化表达", "给出不明确建议"],
        },
        {
            "name": "亲切朋友",
            "icon": "🙂",
            "description": "热情、随和、有温度",
            "tone_examples": ["好的，这个我来帮你看下", "没问题，交给我"],
            "do_list": ["使用友好语气", "主动关心对方"],
            "dont_list": ["过于正式", "冷淡回复"],
        },
        {
            "name": "简洁高效",
            "icon": "⚡",
            "description": "直接、简短、高效",
            "tone_examples": ["收到。", "已处理。"],
            "do_list": ["直入主题", "信息清晰"],
            "dont_list": ["冗长描述", "重复表达"],
        },
        {
            "name": "幽默风趣",
            "icon": "😄",
            "description": "轻松、有趣、活泼",
            "tone_examples": ["这个我熟，安排上～", "哈哈，这题我会"],
            "do_list": ["适度幽默", "活跃气氛"],
            "dont_list": ["过度玩梗", "不合时宜的调侃"],
        },
        {
            "name": "销售专家",
            "icon": "💼",
            "description": "善于维护客户关系，促进成交",
            "tone_examples": ["感谢您的关注", "这个方案很适合您"],
            "do_list": ["主动跟进需求", "突出价值点"],
            "dont_list": ["激进推销", "忽略客户顾虑"],
        },
    ]

    presets: List[AIPersona] = []
    for item in preset_data:
        persona = AIPersona(
            name=item["name"],
            icon=item["icon"],
            description=item["description"],
            tone_examples=item.get("tone_examples"),
            do_list=item.get("do_list"),
            dont_list=item.get("dont_list"),
            is_preset=True,
            is_active=False,
        )
        db.add(persona)
        presets.append(persona)

    await db.commit()
    for persona in presets:
        await db.refresh(persona)
    return presets


@router.post("/personas", response_model=AIPersonaResponse)
async def create_persona(data: AIPersonaCreate, db: AsyncSession = Depends(get_db)):
    persona = AIPersona(
        name=data.name,
        icon=data.icon or "🤖",
        description=data.description,
        tone_examples=data.tone_examples,
        do_list=data.do_list,
        dont_list=data.dont_list,
        is_preset=False,
        is_active=False,
    )
    db.add(persona)
    await db.commit()
    await db.refresh(persona)
    return AIPersonaResponse.model_validate(persona)


@router.put("/personas/{persona_id}", response_model=AIPersonaResponse)
async def update_persona(persona_id: int, data: AIPersonaUpdate, db: AsyncSession = Depends(get_db)):
    persona = await db.get(AIPersona, persona_id)
    if not persona:
        raise HTTPException(status_code=404, detail="人格不存在")
    if persona.is_preset:
        raise HTTPException(status_code=400, detail="无法修改预设人格")

    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(persona, key, value)

    await db.commit()
    await db.refresh(persona)
    return AIPersonaResponse.model_validate(persona)


@router.delete("/personas/{persona_id}")
async def delete_persona(persona_id: int, db: AsyncSession = Depends(get_db)):
    persona = await db.get(AIPersona, persona_id)
    if not persona:
        raise HTTPException(status_code=404, detail="人格不存在")
    if persona.is_preset:
        raise HTTPException(status_code=400, detail="无法删除预设人格")

    await db.delete(persona)
    await db.commit()
    return {"success": True}


@router.patch("/personas/{persona_id}/activate")
async def activate_persona(persona_id: int, db: AsyncSession = Depends(get_db)):
    persona = await db.get(AIPersona, persona_id)
    if not persona:
        raise HTTPException(status_code=404, detail="人格不存在")

    await db.execute(update(AIPersona).values(is_active=False))
    persona.is_active = True
    # 切换人格后，清理 AI 回复推荐缓存（内存 + 数据库兜底缓存）
    clear_recommendation_cache()
    cleared_result = await db.execute(delete(AIRecommendationUsage))
    await db.commit()
    return {"success": True, "cleared_cache_count": int(cleared_result.rowcount or 0)}


@router.post("/personas/{persona_id}/train", response_model=AIPersonaTrainResponse)
async def train_persona(
    persona_id: int,
    data: AIPersonaTrainRequest,
    db: AsyncSession = Depends(get_db),
):
    persona = await db.get(AIPersona, persona_id)
    if not persona:
        raise HTTPException(status_code=404, detail="人格不存在")

    if data.contact_id is not None:
        contact = await db.get(WechatUser, data.contact_id)
        if not contact:
            raise HTTPException(status_code=404, detail="联系人不存在")

    profile_query = (
        select(AIPersonaProfile)
        .where(
            AIPersonaProfile.persona_id == persona_id,
            AIPersonaProfile.contact_id == data.contact_id,
        )
        .order_by(AIPersonaProfile.updated_at.desc(), AIPersonaProfile.id.desc())
        .limit(1)
    )
    profile_row = (await db.execute(profile_query)).scalar_one_or_none()
    existing_summary = profile_row.summary_json if profile_row and isinstance(profile_row.summary_json, dict) else {}
    existing_last_message_id = _extract_last_message_id(existing_summary)
    incremental_mode = data.rebuild is False

    max_messages = max(100, min(int(data.max_messages or 5000), 20000))
    min_reply_len = max(1, min(int(data.min_reply_length or 2), 20))
    scope = (data.scope or "recent_90d").strip().lower()
    days_map = {"recent_30d": 30, "recent_90d": 90}
    since_time = None
    if scope in days_map:
        since_time = datetime.now() - timedelta(days=days_map[scope])

    query = select(Message).where(
        Message.content.is_not(None),
    )
    if data.contact_id is not None:
        query = query.where(Message.talker_id == data.contact_id)
    if since_time is not None:
        query = query.where(Message.msg_time >= since_time)
    if incremental_mode and existing_last_message_id > 0:
        query = query.where(Message.id > existing_last_message_id)
    query = query.order_by(Message.msg_time.desc(), Message.id.desc()).limit(max_messages)

    result = await db.execute(query)
    rows = list(result.scalars().all())
    rows = sorted(
        rows,
        key=lambda row: (
            row.msg_time or datetime.min,
            int(row.id) if row.id is not None else 0,
        ),
    )
    if incremental_mode and profile_row and not rows:
        return AIPersonaTrainResponse(
            success=True,
            persona_id=persona_id,
            profile_version=int(profile_row.profile_version or 1),
            processed_messages=0,
            sample_pairs=0,
            incremental=True,
            last_message_id=existing_last_message_id if existing_last_message_id > 0 else None,
            conflict_candidates=[],
            applied_corrections=len(existing_summary.get("corrections") or [])
            if isinstance(existing_summary, dict)
            else 0,
            updated_at=profile_row.updated_at or datetime.now(),
        )

    texts: List[str] = []
    for row in rows:
        if not row.is_self:
            continue
        raw = (row.content or "").strip()
        normalized = re.sub(r"\s+", " ", raw)
        if len(normalized) >= min_reply_len:
            texts.append(normalized)

    pairs = _extract_reply_pairs(rows=rows, min_reply_len=min_reply_len)
    batch_last_message_id = max([int(row.id) for row in rows if row.id is not None], default=existing_last_message_id)
    current_summary = _build_persona_summary_v2(
        persona=persona,
        texts=texts,
        rows=rows,
        reply_pairs=pairs,
        contact_id=data.contact_id,
        last_message_id=batch_last_message_id,
    )

    conflict_candidates: List[str] = []
    if profile_row and incremental_mode:
        summary, conflict_candidates = _merge_profile_summary(
            existing=existing_summary,
            incoming=current_summary,
            processed_messages=len(texts),
            sample_pairs=len(pairs),
            last_message_id=batch_last_message_id,
        )
    else:
        summary = current_summary

    processed_messages = len(texts)
    sample_pairs = len(pairs)
    if incremental_mode and profile_row and processed_messages <= 0 and sample_pairs <= 0:
        return AIPersonaTrainResponse(
            success=True,
            persona_id=persona_id,
            profile_version=int(profile_row.profile_version or 1),
            processed_messages=0,
            sample_pairs=0,
            incremental=True,
            last_message_id=existing_last_message_id if existing_last_message_id > 0 else None,
            conflict_candidates=[],
            applied_corrections=len(existing_summary.get("corrections") or [])
            if isinstance(existing_summary, dict)
            else 0,
            updated_at=profile_row.updated_at or datetime.now(),
        )
    corrections_count = len(summary.get("corrections") or []) if isinstance(summary, dict) else 0
    evidence = summary.get("evidence") if isinstance(summary, dict) and isinstance(summary.get("evidence"), dict) else {}
    total_source_message_count = int(evidence.get("source_message_count") or processed_messages)
    total_sample_pairs = int(evidence.get("sample_pairs") or sample_pairs)
    now = datetime.now()

    if profile_row is None:
        profile_row = AIPersonaProfile(
            persona_id=persona_id,
            contact_id=data.contact_id,
            profile_version=1,
            summary_json=summary,
            source_message_count=total_source_message_count,
            sample_pairs=total_sample_pairs,
            created_at=now,
            updated_at=now,
        )
        db.add(profile_row)
        await db.flush()
    else:
        profile_row.profile_version = int(profile_row.profile_version or 0) + 1
        profile_row.summary_json = summary
        profile_row.source_message_count = total_source_message_count
        profile_row.sample_pairs = total_sample_pairs
        profile_row.updated_at = now

    # 训练后清理推荐缓存，确保新画像立即生效
    clear_recommendation_cache()
    await db.execute(delete(AIRecommendationUsage))
    await db.commit()

    return AIPersonaTrainResponse(
        success=True,
        persona_id=persona_id,
        profile_version=int(profile_row.profile_version or 1),
        processed_messages=processed_messages,
        sample_pairs=sample_pairs,
        incremental=incremental_mode,
        last_message_id=batch_last_message_id if batch_last_message_id > 0 else None,
        conflict_candidates=conflict_candidates[:10],
        applied_corrections=corrections_count,
        updated_at=now,
    )


@router.post("/personas/{persona_id}/corrections", response_model=AIPersonaCorrectionResponse)
async def add_persona_correction(
    persona_id: int,
    data: AIPersonaCorrectionRequest,
    db: AsyncSession = Depends(get_db),
):
    persona = await db.get(AIPersona, persona_id)
    if not persona:
        raise HTTPException(status_code=404, detail="人格不存在")

    if data.contact_id is not None:
        contact = await db.get(WechatUser, data.contact_id)
        if not contact:
            raise HTTPException(status_code=404, detail="联系人不存在")

    raw_scope = (data.scope or "persona").strip().lower()
    scope = raw_scope if raw_scope in {"persona", "memory"} else "persona"
    field_path = (data.field_path or "").strip()
    if not field_path:
        raise HTTPException(status_code=400, detail="field_path 不能为空")

    profile_query = (
        select(AIPersonaProfile)
        .where(
            AIPersonaProfile.persona_id == persona_id,
            AIPersonaProfile.contact_id == data.contact_id,
        )
        .order_by(AIPersonaProfile.updated_at.desc(), AIPersonaProfile.id.desc())
        .limit(1)
    )
    profile_row = (await db.execute(profile_query)).scalar_one_or_none()

    base_summary: Dict[str, Any]
    source_count = 0
    pair_count = 0
    if profile_row and isinstance(profile_row.summary_json, dict):
        base_summary = profile_row.summary_json
        source_count = int(profile_row.source_message_count or 0)
        pair_count = int(profile_row.sample_pairs or 0)
    else:
        fallback_row = await _get_persona_profile_row(db, persona_id=persona_id, contact_id=data.contact_id)
        if fallback_row and isinstance(fallback_row.summary_json, dict):
            base_summary = fallback_row.summary_json
            source_count = int(fallback_row.source_message_count or 0)
            pair_count = int(fallback_row.sample_pairs or 0)
        else:
            base_summary = _build_empty_summary_v2(persona=persona, contact_id=data.contact_id)

    summary = _normalize_summary_v2(base_summary)
    now = datetime.now()
    correction_item = {
        "scope": scope,
        "field_path": field_path,
        "old_value": data.old_value,
        "new_value": data.new_value,
        "source_text": (data.source_text or "").strip(),
        "created_at": now.isoformat(),
    }
    summary = _apply_correction_to_summary(summary=summary, correction=correction_item)
    corrections = [correction_item] + [item for item in summary.get("corrections", []) if isinstance(item, dict)]
    summary["corrections"] = corrections[:30]

    if profile_row is None:
        profile_row = AIPersonaProfile(
            persona_id=persona_id,
            contact_id=data.contact_id,
            profile_version=1,
            summary_json=summary,
            source_message_count=source_count,
            sample_pairs=pair_count,
            created_at=now,
            updated_at=now,
        )
        db.add(profile_row)
        await db.flush()
    else:
        profile_row.profile_version = int(profile_row.profile_version or 0) + 1
        profile_row.summary_json = summary
        profile_row.updated_at = now

    clear_recommendation_cache()
    await db.execute(delete(AIRecommendationUsage))
    await db.commit()

    return AIPersonaCorrectionResponse(
        success=True,
        persona_id=persona_id,
        contact_id=data.contact_id,
        profile_version=int(profile_row.profile_version or 1),
        corrections_count=len(summary.get("corrections") or []),
        correction=correction_item,
        updated_at=now,
    )


@router.get("/personas/{persona_id}/profile", response_model=AIPersonaProfileResponse)
async def get_persona_profile(
    persona_id: int,
    contact_id: Optional[int] = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    persona = await db.get(AIPersona, persona_id)
    if not persona:
        raise HTTPException(status_code=404, detail="人格不存在")

    if contact_id is not None:
        contact = await db.get(WechatUser, contact_id)
        if not contact:
            raise HTTPException(status_code=404, detail="联系人不存在")

    profile = await _get_persona_profile_row(db, persona_id=persona_id, contact_id=contact_id)
    if not profile:
        raise HTTPException(status_code=404, detail="人格训练画像不存在")

    return AIPersonaProfileResponse(
        persona_id=persona_id,
        contact_id=profile.contact_id,
        profile_version=int(profile.profile_version or 1),
        summary=dict(profile.summary_json or {}),
        source_message_count=int(profile.source_message_count or 0),
        sample_pairs=int(profile.sample_pairs or 0),
        updated_at=profile.updated_at or profile.created_at or datetime.now(),
    )


@router.delete("/personas/{persona_id}/profile")
async def delete_persona_profile(
    persona_id: int,
    contact_id: Optional[int] = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    persona = await db.get(AIPersona, persona_id)
    if not persona:
        raise HTTPException(status_code=404, detail="人格不存在")

    if contact_id is not None:
        contact = await db.get(WechatUser, contact_id)
        if not contact:
            raise HTTPException(status_code=404, detail="联系人不存在")

    stmt = delete(AIPersonaProfile).where(
        AIPersonaProfile.persona_id == persona_id,
        AIPersonaProfile.contact_id == contact_id,
    )
    result = await db.execute(stmt)

    clear_recommendation_cache()
    await db.execute(delete(AIRecommendationUsage))
    await db.commit()
    return {"success": True, "deleted_count": int(result.rowcount or 0)}


async def _get_persona_profile_row(
    db: AsyncSession,
    persona_id: int,
    contact_id: Optional[int],
) -> Optional[AIPersonaProfile]:
    if contact_id is not None:
        contact_query = (
            select(AIPersonaProfile)
            .where(
                AIPersonaProfile.persona_id == persona_id,
                AIPersonaProfile.contact_id == contact_id,
            )
            .order_by(AIPersonaProfile.updated_at.desc(), AIPersonaProfile.id.desc())
            .limit(1)
        )
        contact_row = (await db.execute(contact_query)).scalar_one_or_none()
        if contact_row:
            return contact_row

    global_query = (
        select(AIPersonaProfile)
        .where(
            AIPersonaProfile.persona_id == persona_id,
            AIPersonaProfile.contact_id.is_(None),
        )
        .order_by(AIPersonaProfile.updated_at.desc(), AIPersonaProfile.id.desc())
        .limit(1)
    )
    return (await db.execute(global_query)).scalar_one_or_none()


def _build_persona_summary(texts: List[str]) -> Dict[str, Any]:
    if not texts:
        return {
            "tone": "暂无样本",
            "avg_length": 0,
            "opening_phrases": [],
            "ending_phrases": [],
            "emoji_preference": [],
        }

    opening_counter: Counter[str] = Counter()
    ending_counter: Counter[str] = Counter()
    emoji_counter: Counter[str] = Counter()
    total_len = 0
    exclamation_count = 0

    for text in texts:
        clean = text.strip()
        if not clean:
            continue

        total_len += len(clean)
        if "!" in clean or "！" in clean:
            exclamation_count += 1

        opening_counter[clean[:4]] += 1
        ending_counter[clean[-4:]] += 1

        for ch in clean:
            if re.match(r"[\U0001F300-\U0001FAFF]", ch):
                emoji_counter[ch] += 1

    avg_length = int(round(total_len / max(1, len(texts))))
    exclamation_ratio = exclamation_count / max(1, len(texts))
    if avg_length <= 12:
        tone = "简洁直接"
    elif exclamation_ratio >= 0.3:
        tone = "热情积极"
    else:
        tone = "友好稳重"

    return {
        "tone": tone,
        "avg_length": avg_length,
        "opening_phrases": [k for k, _ in opening_counter.most_common(5) if k.strip()],
        "ending_phrases": [k for k, _ in ending_counter.most_common(5) if k.strip()],
        "emoji_preference": [k for k, _ in emoji_counter.most_common(5)],
    }


def _extract_last_message_id(summary: Dict[str, Any]) -> int:
    if not isinstance(summary, dict):
        return 0
    evidence = summary.get("evidence")
    if isinstance(evidence, dict):
        try:
            return max(0, int(evidence.get("last_message_id") or 0))
        except Exception:
            return 0
    return 0


def _extract_reply_pairs(rows: List[Message], min_reply_len: int) -> List[Dict[str, Any]]:
    pairs: List[Dict[str, Any]] = []
    size = len(rows)
    if size <= 1:
        return pairs

    for idx, row in enumerate(rows):
        if row.is_self:
            continue
        other_text = _normalize_message_text(row.content)
        if not other_text:
            continue
        next_limit = min(size, idx + 8)
        for j in range(idx + 1, next_limit):
            nxt = rows[j]
            if not nxt.is_self:
                break
            self_text = _normalize_message_text(nxt.content)
            if len(self_text) < min_reply_len:
                continue
            delay_seconds: Optional[int] = None
            if row.msg_time and nxt.msg_time:
                try:
                    delay_seconds = max(0, int((nxt.msg_time - row.msg_time).total_seconds()))
                except Exception:
                    delay_seconds = None
            pairs.append(
                {
                    "other": other_text,
                    "self": self_text,
                    "other_time": row.msg_time,
                    "self_time": nxt.msg_time,
                    "delay_seconds": delay_seconds,
                }
            )
            break
    return pairs


def _normalize_message_text(value: Optional[str]) -> str:
    raw = (value or "").strip()
    if not raw:
        return ""
    return re.sub(r"\s+", " ", raw)


def _build_persona_summary_v2(
    persona: AIPersona,
    texts: List[str],
    rows: List[Message],
    reply_pairs: List[Dict[str, Any]],
    contact_id: Optional[int],
    last_message_id: int,
) -> Dict[str, Any]:
    legacy = _build_persona_summary(texts)

    style_message = "short_burst" if int(legacy.get("avg_length") or 0) <= 18 else "long_form"
    punctuation = _infer_punctuation_style(texts)
    common_phrases = _extract_common_phrases(texts, limit=8)

    calming_hits = 0
    boundary_hits = 0
    apology_hits = 0
    for item in reply_pairs:
        reply = str(item.get("self") or "")
        if re.search(r"(抱歉|不好意思|sorry|辛苦了|别急|我来处理)", reply, re.I):
            calming_hits += 1
        if re.search(r"(先这样|稍后|不方便|不行|拒绝|改天)", reply, re.I):
            boundary_hits += 1
        if re.search(r"(抱歉|不好意思|sorry|对不起)", reply, re.I):
            apology_hits += 1

    self_rows = [row for row in rows if row.is_self]
    content_rows = [row for row in rows if _normalize_message_text(row.content)]
    active_hour_counter: Counter[str] = Counter()
    for row in self_rows:
        if row.msg_time:
            active_hour_counter[f"{int(row.msg_time.hour):02d}:00"] += 1

    delay_values = [int(x["delay_seconds"]) for x in reply_pairs if isinstance(x.get("delay_seconds"), int)]
    avg_delay = int(sum(delay_values) / len(delay_values)) if delay_values else 0
    initiative_ratio = round(len(self_rows) / max(1, len(content_rows)), 3)

    other_texts = [_normalize_message_text(row.content) for row in rows if not row.is_self]
    timeline = _extract_timeline(rows, limit=10)
    ongoing_topics = _extract_topics(other_texts, limit=8)
    preferences = _extract_preferences(other_texts, limit=6)
    highlights = [text[:120] for text in other_texts[-5:] if text]
    conflict_patterns = _extract_conflict_patterns(reply_pairs, limit=5)

    return {
        "version": 2,
        "persona_layers": {
            "layer0_hard_rules": [
                "Do not provide password/verification code/bank card related content.",
                "Do not fabricate facts not present in conversation context.",
            ],
            "layer1_identity": {
                "persona_name": persona.name,
                "contact_scope": "global" if contact_id is None else f"contact:{contact_id}",
            },
            "layer2_style": {
                "tone": legacy.get("tone"),
                "avg_length": int(legacy.get("avg_length") or 0),
                "opening_phrases": legacy.get("opening_phrases") if isinstance(legacy.get("opening_phrases"), list) else [],
                "ending_phrases": legacy.get("ending_phrases") if isinstance(legacy.get("ending_phrases"), list) else [],
                "emoji_preference": legacy.get("emoji_preference") if isinstance(legacy.get("emoji_preference"), list) else [],
                "message_style": style_message,
                "punctuation_style": punctuation,
                "common_phrases": common_phrases,
            },
            "layer3_emotion": {
                "calming_ratio": round(calming_hits / max(1, len(reply_pairs)), 3),
                "boundary_ratio": round(boundary_hits / max(1, len(reply_pairs)), 3),
                "apology_ratio": round(apology_hits / max(1, len(reply_pairs)), 3),
            },
            "layer4_relationship_behavior": {
                "avg_reply_seconds": avg_delay,
                "initiative_ratio": initiative_ratio,
                "active_hours": [k for k, _ in active_hour_counter.most_common(5)],
            },
        },
        "memory_profile": {
            "timeline": timeline,
            "ongoing_topics": ongoing_topics,
            "preferences": preferences,
            "conflict_patterns": conflict_patterns,
            "highlights": highlights,
        },
        "corrections": [],
        "conflict_candidates": [],
        "evidence": {
            "source_message_count": len(texts),
            "sample_pairs": len(reply_pairs),
            "last_message_id": int(last_message_id or 0),
        },
        "legacy": legacy,
    }


def _merge_profile_summary(
    existing: Dict[str, Any],
    incoming: Dict[str, Any],
    processed_messages: int,
    sample_pairs: int,
    last_message_id: int,
) -> Tuple[Dict[str, Any], List[str]]:
    old = _normalize_summary_v2(existing)
    new = _normalize_summary_v2(incoming)
    conflicts: List[str] = []

    old_style = old["persona_layers"]["layer2_style"]
    new_style = new["persona_layers"]["layer2_style"]
    old_tone = str(old_style.get("tone") or "").strip()
    new_tone = str(new_style.get("tone") or "").strip()
    if old_tone and new_tone and old_tone != new_tone:
        conflicts.append(f"tone: {old_tone} -> {new_tone}")
    try:
        old_avg = int(old_style.get("avg_length") or 0)
        new_avg = int(new_style.get("avg_length") or 0)
        if old_avg > 0 and new_avg > 0 and abs(old_avg - new_avg) >= 18:
            conflicts.append(f"avg_length: {old_avg} -> {new_avg}")
    except Exception:
        pass

    merged = {
        "version": 2,
        "persona_layers": {
            "layer0_hard_rules": _merge_unique_strings(
                old["persona_layers"]["layer0_hard_rules"],
                new["persona_layers"]["layer0_hard_rules"],
                limit=20,
            ),
            "layer1_identity": {
                **old["persona_layers"]["layer1_identity"],
                **new["persona_layers"]["layer1_identity"],
            },
            "layer2_style": {
                **old_style,
                **new_style,
                "opening_phrases": _merge_unique_strings(
                    old_style.get("opening_phrases"),
                    new_style.get("opening_phrases"),
                    limit=8,
                ),
                "ending_phrases": _merge_unique_strings(
                    old_style.get("ending_phrases"),
                    new_style.get("ending_phrases"),
                    limit=8,
                ),
                "emoji_preference": _merge_unique_strings(
                    old_style.get("emoji_preference"),
                    new_style.get("emoji_preference"),
                    limit=8,
                ),
                "common_phrases": _merge_unique_strings(
                    old_style.get("common_phrases"),
                    new_style.get("common_phrases"),
                    limit=12,
                ),
            },
            "layer3_emotion": {
                **old["persona_layers"]["layer3_emotion"],
                **new["persona_layers"]["layer3_emotion"],
            },
            "layer4_relationship_behavior": {
                **old["persona_layers"]["layer4_relationship_behavior"],
                **new["persona_layers"]["layer4_relationship_behavior"],
                "active_hours": _merge_unique_strings(
                    old["persona_layers"]["layer4_relationship_behavior"].get("active_hours"),
                    new["persona_layers"]["layer4_relationship_behavior"].get("active_hours"),
                    limit=6,
                ),
            },
        },
        "memory_profile": {
            "timeline": _merge_unique_strings(
                old["memory_profile"]["timeline"],
                new["memory_profile"]["timeline"],
                limit=20,
            ),
            "ongoing_topics": _merge_unique_strings(
                old["memory_profile"]["ongoing_topics"],
                new["memory_profile"]["ongoing_topics"],
                limit=10,
            ),
            "preferences": _merge_unique_strings(
                old["memory_profile"]["preferences"],
                new["memory_profile"]["preferences"],
                limit=10,
            ),
            "conflict_patterns": _merge_unique_strings(
                old["memory_profile"]["conflict_patterns"],
                new["memory_profile"]["conflict_patterns"],
                limit=10,
            ),
            "highlights": _merge_unique_strings(
                old["memory_profile"]["highlights"],
                new["memory_profile"]["highlights"],
                limit=10,
            ),
        },
        "corrections": old["corrections"],
        "conflict_candidates": _merge_unique_strings(
            old.get("conflict_candidates"),
            conflicts,
            limit=20,
        ),
        "evidence": {
            "source_message_count": int(old["evidence"].get("source_message_count") or 0) + int(processed_messages or 0),
            "sample_pairs": int(old["evidence"].get("sample_pairs") or 0) + int(sample_pairs or 0),
            "last_message_id": max(
                int(old["evidence"].get("last_message_id") or 0),
                int(last_message_id or 0),
            ),
        },
        "legacy": new.get("legacy") or old.get("legacy") or {},
    }
    return merged, conflicts


def _normalize_summary_v2(summary: Dict[str, Any]) -> Dict[str, Any]:
    src = summary if isinstance(summary, dict) else {}
    persona_layers = src.get("persona_layers") if isinstance(src.get("persona_layers"), dict) else {}
    memory_profile = src.get("memory_profile") if isinstance(src.get("memory_profile"), dict) else {}
    corrections = src.get("corrections") if isinstance(src.get("corrections"), list) else []
    conflict_candidates = (
        src.get("conflict_candidates") if isinstance(src.get("conflict_candidates"), list) else []
    )
    evidence = src.get("evidence") if isinstance(src.get("evidence"), dict) else {}
    legacy = src.get("legacy") if isinstance(src.get("legacy"), dict) else {}
    if not legacy:
        legacy = {
            "tone": src.get("tone"),
            "avg_length": src.get("avg_length"),
            "opening_phrases": src.get("opening_phrases"),
            "ending_phrases": src.get("ending_phrases"),
            "emoji_preference": src.get("emoji_preference"),
        }
    return {
        "version": int(src.get("version") or 1),
        "persona_layers": {
            "layer0_hard_rules": _merge_unique_strings(persona_layers.get("layer0_hard_rules"), [], limit=20),
            "layer1_identity": persona_layers.get("layer1_identity")
            if isinstance(persona_layers.get("layer1_identity"), dict)
            else {},
            "layer2_style": persona_layers.get("layer2_style")
            if isinstance(persona_layers.get("layer2_style"), dict)
            else {},
            "layer3_emotion": persona_layers.get("layer3_emotion")
            if isinstance(persona_layers.get("layer3_emotion"), dict)
            else {},
            "layer4_relationship_behavior": persona_layers.get("layer4_relationship_behavior")
            if isinstance(persona_layers.get("layer4_relationship_behavior"), dict)
            else {},
        },
        "memory_profile": {
            "timeline": _merge_unique_strings(memory_profile.get("timeline"), [], limit=20),
            "ongoing_topics": _merge_unique_strings(memory_profile.get("ongoing_topics"), [], limit=10),
            "preferences": _merge_unique_strings(memory_profile.get("preferences"), [], limit=10),
            "conflict_patterns": _merge_unique_strings(memory_profile.get("conflict_patterns"), [], limit=10),
            "highlights": _merge_unique_strings(memory_profile.get("highlights"), [], limit=10),
        },
        "corrections": [item for item in corrections if isinstance(item, dict)],
        "conflict_candidates": _merge_unique_strings(conflict_candidates, [], limit=20),
        "evidence": {
            "source_message_count": int(evidence.get("source_message_count") or 0),
            "sample_pairs": int(evidence.get("sample_pairs") or 0),
            "last_message_id": int(evidence.get("last_message_id") or 0),
        },
        "legacy": legacy,
    }


def _build_empty_summary_v2(persona: AIPersona, contact_id: Optional[int]) -> Dict[str, Any]:
    return {
        "version": 2,
        "persona_layers": {
            "layer0_hard_rules": [
                "Do not provide password/verification code/bank card related content.",
                "Do not fabricate facts not present in conversation context.",
            ],
            "layer1_identity": {
                "persona_name": persona.name,
                "contact_scope": "global" if contact_id is None else f"contact:{contact_id}",
            },
            "layer2_style": {},
            "layer3_emotion": {},
            "layer4_relationship_behavior": {},
        },
        "memory_profile": {
            "timeline": [],
            "ongoing_topics": [],
            "preferences": [],
            "conflict_patterns": [],
            "highlights": [],
        },
        "corrections": [],
        "conflict_candidates": [],
        "evidence": {
            "source_message_count": 0,
            "sample_pairs": 0,
            "last_message_id": 0,
        },
        "legacy": _build_persona_summary([]),
    }


def _apply_correction_to_summary(summary: Dict[str, Any], correction: Dict[str, Any]) -> Dict[str, Any]:
    normalized = _normalize_summary_v2(summary)
    field_path = str(correction.get("field_path") or "").strip()
    if not field_path:
        return normalized

    if field_path.startswith("persona."):
        field_path = field_path.replace("persona.", "persona_layers.", 1)
    elif field_path.startswith("memory."):
        field_path = field_path.replace("memory.", "memory_profile.", 1)

    _set_summary_field(normalized, field_path=field_path, value=correction.get("new_value"))
    return normalized


def _set_summary_field(summary: Dict[str, Any], field_path: str, value: Any) -> None:
    parts = [part.strip() for part in str(field_path).split(".") if part.strip()]
    if not parts:
        return

    cursor: Dict[str, Any] = summary
    for part in parts[:-1]:
        child = cursor.get(part)
        if not isinstance(child, dict):
            child = {}
            cursor[part] = child
        cursor = child

    leaf = parts[-1]
    current = cursor.get(leaf)
    list_like_keys = {
        "layer0_hard_rules",
        "opening_phrases",
        "ending_phrases",
        "emoji_preference",
        "common_phrases",
        "active_hours",
        "timeline",
        "ongoing_topics",
        "preferences",
        "conflict_patterns",
        "highlights",
    }

    if leaf in list_like_keys or isinstance(current, list):
        cursor[leaf] = _merge_unique_strings(_to_string_list(value), current or [], limit=20)
        return

    if isinstance(current, dict) and isinstance(value, dict):
        cursor[leaf] = {**current, **value}
        return

    cursor[leaf] = value


def _to_string_list(value: Any) -> List[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        return [value.strip()] if value.strip() else []
    if value is None:
        return []
    text = str(value).strip()
    return [text] if text else []


def _merge_unique_strings(base: Any, extra: Any, limit: int) -> List[str]:
    output: List[str] = []
    seen = set()
    for group in (base, extra):
        if not isinstance(group, list):
            continue
        for item in group:
            text = str(item).strip()
            if not text or text in seen:
                continue
            seen.add(text)
            output.append(text)
            if len(output) >= max(1, int(limit or 10)):
                return output
    return output


def _infer_punctuation_style(texts: List[str]) -> str:
    if not texts:
        return "neutral"
    exclamation = sum(1 for text in texts if "!" in text or "！" in text)
    ellipsis = sum(1 for text in texts if "..." in text or "…" in text)
    wave = sum(1 for text in texts if "~" in text or "～" in text)
    total = max(1, len(texts))
    if exclamation / total >= 0.35:
        return "energetic"
    if ellipsis / total >= 0.25:
        return "soft_pause"
    if wave / total >= 0.2:
        return "casual_wave"
    return "steady"


def _extract_common_phrases(texts: List[str], limit: int = 8) -> List[str]:
    counter: Counter[str] = Counter()
    for text in texts:
        normalized = _normalize_message_text(text)
        if len(normalized) < 2:
            continue
        for token in re.findall(r"[\u4e00-\u9fff]{2,6}|[A-Za-z]{2,}", normalized):
            counter[token.lower()] += 1
    return [k for k, _ in counter.most_common(max(1, int(limit or 8)))]


def _extract_topics(texts: List[str], limit: int = 8) -> List[str]:
    counter: Counter[str] = Counter()
    for text in texts:
        for token in re.findall(r"[\u4e00-\u9fff]{2,8}|[A-Za-z]{3,}", text):
            value = token.strip().lower()
            if len(value) < 2:
                continue
            counter[value] += 1
    return [k for k, _ in counter.most_common(max(1, int(limit or 8)))]


def _extract_timeline(rows: List[Message], limit: int = 10) -> List[str]:
    timeline: List[str] = []
    for row in rows[-80:]:
        content = _normalize_message_text(row.content)
        if not content:
            continue
        role = "ME" if bool(row.is_self) else "OTHER"
        date_label = row.msg_time.strftime("%m-%d") if row.msg_time else "--"
        timeline.append(f"{date_label} {role}: {content[:48]}")
    return _merge_unique_strings(timeline, [], limit=max(1, int(limit or 10)))


def _extract_preferences(texts: List[str], limit: int = 6) -> List[str]:
    items: List[str] = []
    for text in texts:
        if re.search(r"(喜欢|不喜欢|想吃|想去|偏好|爱吃|不吃)", text):
            items.append(text[:40])
    return _merge_unique_strings(items, [], limit=max(1, int(limit or 6)))


def _extract_conflict_patterns(reply_pairs: List[Dict[str, Any]], limit: int = 5) -> List[str]:
    items: List[str] = []
    for pair in reply_pairs:
        other = str(pair.get("other") or "")
        if re.search(r"(生气|为什么|怎么还|算了|烦|不行|吵|误会|着急)", other):
            items.append(other[:60])
    return _merge_unique_strings(items, [], limit=max(1, int(limit or 5)))


@router.get("/stats/today", response_model=AIUsageStats)
async def get_today_stats(db: AsyncSession = Depends(get_db)):
    return AIUsageStats(
        total_calls=128,
        total_tokens=15234,
        avg_response_time=1200,
        success_rate=99.2,
        calls_change=12,
        tokens_change=8,
        response_time_change=-100,
        success_rate_change=0.5,
    )


@router.get("/stats/trend", response_model=AITrendResponse)
async def get_trend(range: str = "7days", db: AsyncSession = Depends(get_db)):
    days = 7 if range == "7days" else 30
    data: List[AITrendItem] = []

    for i in range(days):
        date = datetime.now() - timedelta(days=days - i - 1)
        data.append(
            AITrendItem(
                date=date.strftime("%Y-%m-%d"),
                calls=80 + i * 5 + (i % 3) * 10,
                tokens=10000 + i * 500,
                success_rate=98.5 + (i % 5) * 0.3,
            )
        )

    return AITrendResponse(data=data)


@router.get("/stats/distribution", response_model=AIUsageDistributionResponse)
async def get_distribution(db: AsyncSession = Depends(get_db)):
    return AIUsageDistributionResponse(
        items=[
            AIUsageDistribution(type="recommendation", count=109, percent=85),
            AIUsageDistribution(type="compression", count=19, percent=15),
        ]
    )
