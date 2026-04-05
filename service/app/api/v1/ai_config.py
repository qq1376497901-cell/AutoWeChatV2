from datetime import datetime, timedelta
from time import perf_counter
from typing import List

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
    AIConfigUpdate,
)

router = APIRouter(tags=["AI配置"])


@router.get("/configs", response_model=AIConfigListResponse)
async def get_configs(db: AsyncSession = Depends(get_db)):
    """获取AI配置列表。"""
    query = select(AIConfig).order_by(AIConfig.is_active.desc(), AIConfig.created_at.desc())
    result = await db.execute(query)
    configs = list(result.scalars().all())

    return AIConfigListResponse(
        items=[AIConfigResponse.model_validate(config) for config in configs],
        total=len(configs),
    )


@router.get("/configs/{config_id}", response_model=AIConfigResponse)
async def get_config(config_id: int, db: AsyncSession = Depends(get_db)):
    """获取单个AI配置。"""
    config = await db.get(AIConfig, config_id)
    if not config:
        raise HTTPException(status_code=404, detail="配置不存在")

    return AIConfigResponse.model_validate(config)


@router.post("/configs", response_model=AIConfigResponse)
async def create_config(data: AIConfigCreate, db: AsyncSession = Depends(get_db)):
    """创建AI配置，并默认激活新配置（符合主页面“保存并激活”行为）。"""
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
    """更新AI配置。"""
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
    """删除AI配置。"""
    config = await db.get(AIConfig, config_id)
    if not config:
        raise HTTPException(status_code=404, detail="配置不存在")

    if config.is_active:
        raise HTTPException(status_code=400, detail="无法删除当前激活的配置")

    await db.delete(config)
    await db.commit()
    return {"success": True}


@router.patch("/configs/{config_id}/activate")
async def activate_config(config_id: int, db: AsyncSession = Depends(get_db)):
    """激活指定AI配置。"""
    config = await db.get(AIConfig, config_id)
    if not config:
        raise HTTPException(status_code=404, detail="配置不存在")

    await db.execute(update(AIConfig).values(is_active=False))
    config.is_active = True
    await db.commit()

    return {"success": True}


@router.post("/configs/test", response_model=AITestResult)
async def test_connection_new(data: AITestRequest):
    """测试新配置连接（未保存）。"""
    return await _test_ai_connection(data.base_url, data.api_key, data.model)


@router.post("/configs/{config_id}/test", response_model=AITestResult)
async def test_connection_saved(config_id: int, db: AsyncSession = Depends(get_db)):
    """测试已保存配置连接。"""
    config = await db.get(AIConfig, config_id)
    if not config:
        raise HTTPException(status_code=404, detail="配置不存在")

    result = await _test_ai_connection(config.base_url, config.api_key, config.model)
    config.last_test_at = datetime.now()
    config.last_test_result = "success" if result.success else "failed"
    await db.commit()

    return result


async def _test_ai_connection(base_url: str, api_key: str, model: str) -> AITestResult:
    """调用兼容OpenAI协议的`/chat/completions`做连通性检测。"""
    started = perf_counter()

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                base_url.rstrip("/") + "/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model,
                    "messages": [{"role": "user", "content": "Hi"}],
                    "max_tokens": 10,
                },
            )

        response_time = int((perf_counter() - started) * 1000)

        if response.status_code == 200:
            payload = response.json()
            model_name = payload.get("model") or model
            return AITestResult(
                success=True,
                message="连接成功",
                model_info={"name": model_name},
                response_time=response_time,
            )

        error_detail = "未知错误"
        try:
            error_detail = response.json().get("error", {}).get("message") or response.text
        except Exception:
            error_detail = response.text

        return AITestResult(
            success=False,
            message=f"连接失败: {error_detail}",
            response_time=response_time,
        )
    except httpx.TimeoutException:
        return AITestResult(success=False, message="连接超时")
    except Exception as exc:
        return AITestResult(success=False, message=f"连接失败: {exc}")


@router.get("/personas", response_model=AIPersonaListResponse)
async def get_personas(db: AsyncSession = Depends(get_db)):
    """获取人格列表，首次访问时自动初始化预设人格。"""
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
            "icon": "👔",
            "description": "正式、专业、有条理",
            "tone_examples": ["您好，关于您的问题，我建议...", "根据您的需求，我推荐..."],
            "do_list": ["保持专业态度", "提供有依据的建议"],
            "dont_list": ["使用过于口语化表达", "给出不明确建议"],
        },
        {
            "name": "亲切朋友",
            "icon": "😊",
            "description": "热情、随和、有温度",
            "tone_examples": ["好的，这个我来帮你看看", "没问题，包在我身上"],
            "do_list": ["使用友好语气", "主动关心对方"],
            "dont_list": ["过于正式", "冷淡回复"],
        },
        {
            "name": "简洁高效",
            "icon": "⚡",
            "description": "直接、简短、高效",
            "tone_examples": ["好的，已收到。", "明白，我会处理。"],
            "do_list": ["回复简洁", "直奔主题"],
            "dont_list": ["冗长表达", "重复内容"],
        },
        {
            "name": "幽默风趣",
            "icon": "😄",
            "description": "轻松、有趣、活泼",
            "tone_examples": ["哈哈，没问题~", "这个有意思"],
            "do_list": ["适当使用表情", "活跃气氛"],
            "dont_list": ["过于严肃", "生硬回复"],
        },
        {
            "name": "销售专家",
            "icon": "💼",
            "description": "善于维护客户关系，促进成交",
            "tone_examples": ["感谢您的关注", "这个方案非常适合您"],
            "do_list": ["主动跟进客户需求", "给出专业建议"],
            "dont_list": ["过于激进推销", "忽略客户顾虑"],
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
    return presets


@router.post("/personas", response_model=AIPersonaResponse)
async def create_persona(data: AIPersonaCreate, db: AsyncSession = Depends(get_db)):
    """创建自定义人格。"""
    persona = AIPersona(
        name=data.name,
        icon=data.icon or "🎯",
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
    """更新自定义人格。"""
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
    """删除自定义人格。"""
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
    """激活人格。"""
    persona = await db.get(AIPersona, persona_id)
    if not persona:
        raise HTTPException(status_code=404, detail="人格不存在")

    await db.execute(update(AIPersona).values(is_active=False))
    persona.is_active = True
    await db.commit()

    return {"success": True}


@router.get("/stats/today", response_model=AIUsageStats)
async def get_today_stats(db: AsyncSession = Depends(get_db)):
    """获取今日使用统计（当前版本为示例数据）。"""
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
    """获取趋势统计（7天/30天）。"""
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
    """获取功能使用分布（当前版本为示例数据）。"""
    return AIUsageDistributionResponse(
        items=[
            AIUsageDistribution(type="recommendation", count=109, percent=85),
            AIUsageDistribution(type="compression", count=19, percent=15),
        ]
    )
