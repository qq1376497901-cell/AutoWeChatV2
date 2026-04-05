from datetime import datetime, timedelta
from time import perf_counter
from typing import Any, Dict, List, Optional, Tuple

import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.ai_config import AIConfig
from app.models.ai_persona import AIPersona
from app.schemas.ai_config import (
    AIConfigCreate,
    AIConfigListResponse,
    AIConfigResponse,
    AIConfigUpdate,
    AIModelsRequest,
    AIModelsResponse,
    AIPersonaCreate,
    AIPersonaListResponse,
    AIPersonaResponse,
    AIPersonaUpdate,
    AITestRequest,
    AITestResult,
    AITrendItem,
    AITrendResponse,
    AIUsageDistribution,
    AIUsageDistributionResponse,
    AIUsageStats,
)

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
async def test_connection_new(data: AITestRequest):
    return await _test_ai_connection(data.base_url, data.api_key, data.model)


@router.post("/configs/{config_id}/test", response_model=AITestResult)
async def test_connection_saved(config_id: int, db: AsyncSession = Depends(get_db)):
    config = await db.get(AIConfig, config_id)
    if not config:
        raise HTTPException(status_code=404, detail="配置不存在")

    result = await _test_ai_connection(config.base_url, config.api_key, config.model)
    config.last_test_at = datetime.now()
    config.last_test_result = "success" if result.success else "failed"
    await db.commit()
    return result


@router.post("/configs/models", response_model=AIModelsResponse)
async def fetch_models(data: AIModelsRequest):
    items = await _fetch_ai_models(data.base_url, data.api_key)
    return AIModelsResponse(items=items)


async def _fetch_ai_models(base_url: str, api_key: str) -> List[str]:
    base_candidates = _build_base_candidates(base_url)
    errors: List[str] = []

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


async def _test_ai_connection(base_url: str, api_key: str, model: str) -> AITestResult:
    started = perf_counter()
    errors: List[str] = []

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

    for attempt in attempts:
        label = attempt["label"]
        kwargs = attempt["kwargs"]

        try:
            async with httpx.AsyncClient(**kwargs) as client:
                request_kwargs: Dict[str, Any] = {
                    "headers": {
                        **headers,
                        "Accept": "application/json",
                        "User-Agent": "AutoWeChatV2/ai-config-check",
                    }
                }
                if json_body is not None:
                    request_kwargs["json"] = json_body
                response = await client.request(method, url, **request_kwargs)
            return response, network_errors
        except httpx.TimeoutException:
            network_errors.append(f"{label}=timeout")
        except httpx.ConnectError as exc:
            network_errors.append(f"{label}=connect_error: {exc}")
        except Exception as exc:
            network_errors.append(f"{label}=error: {exc}")

    return None, network_errors


def _extract_error_detail(response: httpx.Response) -> str:
    try:
        payload = response.json()
        if isinstance(payload, dict):
            return payload.get("error", {}).get("message") or response.text
    except Exception:
        pass
    return response.text or "未知错误"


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
    await db.commit()
    return {"success": True}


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