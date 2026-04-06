import json
import logging
import re
from dataclasses import dataclass
from datetime import datetime
from time import perf_counter
from typing import Any, Dict, List, Optional, Tuple

import httpx
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.ai_recommend_cache import get_recommendation_cache, set_recommendation_cache
from app.models import (
    AIConfig,
    AIPersona,
    AIPersonaProfile,
    AIRecommendation,
    AIRecommendationUsage,
    Message,
    WechatUser,
)
from app.services.ai_call_log_service import new_trace_id, write_ai_call_log
from app.services.chat_archive_service import ChatArchiveService

logger = logging.getLogger(__name__)


@dataclass
class RecommendationResult:
    recommendations: List[str]
    model: str
    usage: Dict[str, int]
    recommendation_ids: List[int]
    mode: str = "recommend"
    profile_version: int = 0


class AIRecommendService:
    """AI recommendation service."""

    STYLE_HINTS: Dict[str, str] = {
        "formal": "Professional and clear.",
        "friendly": "Warm and natural.",
        "concise": "Short and direct.",
        "humorous": "Light and playful but safe.",
    }

    STYLE_FALLBACKS: Dict[str, List[str]] = {
        "formal": [
            "Received. I will confirm the details and reply shortly.",
            "Understood. I am processing this now and will update you soon.",
            "Got it. I will verify first and send you a clear follow-up.",
        ],
        "friendly": [
            "Got it, I will check this now and get back to you soon.",
            "No problem, I am on it and will keep you posted.",
            "Understood, I will handle it first and sync updates right away.",
        ],
        "concise": [
            "Got it, processing now.",
            "Understood, will reply with result shortly.",
            "OK, already following up.",
        ],
        "humorous": [
            "Got it, I am jumping on this now.",
            "Understood, speed mode on, update coming soon.",
            "OK, I will sprint this and report back.",
        ],
    }

    def __init__(self, db: AsyncSession):
        self.db = db

    async def generate_recommendations(
        self,
        contact_id: int,
        style: str = "friendly",
        custom_prompt: Optional[str] = None,
        context_count: int = 10,
        mode: str = "recommend",
        candidate_count: int = 3,
    ) -> RecommendationResult:
        style_key = self._normalize_style(style)
        mode_key = self._normalize_mode(mode)
        limit = max(1, min(int(context_count or 10), 30))
        candidate_limit = max(1, min(int(candidate_count or 3), 5))
        prompt_key = (custom_prompt or "").strip()

        messages = await self._get_recent_messages(contact_id, limit)
        if not messages:
            raise ValueError("No recent messages found, please sync first")

        latest_message = messages[-1]
        if latest_message.id is None:
            raise ValueError("Invalid latest message, please sync and retry")

        persona = await self._get_active_persona()
        persona_profile = await self._get_active_persona_profile(
            contact_id=contact_id,
            persona_id=int(persona.id) if persona and persona.id is not None else None,
        )
        profile_version = int(persona_profile.profile_version or 0) if persona_profile else 0
        style_cache_key = f"{style_key}|{mode_key}"

        cached_payload = get_recommendation_cache(
            contact_id=contact_id,
            latest_message_id=int(latest_message.id),
            style=style_cache_key,
            custom_prompt=prompt_key,
            context_count=limit,
            mode=mode_key,
            persona_profile_version=profile_version,
        )
        if cached_payload:
            return RecommendationResult(
                recommendations=list(cached_payload.get("recommendations") or []),
                model=str(cached_payload.get("model") or "cache"),
                usage=dict(cached_payload.get("usage") or {"prompt_tokens": 0, "completion_tokens": 0}),
                recommendation_ids=[int(x) for x in (cached_payload.get("recommendation_ids") or [])],
                mode=mode_key,
                profile_version=profile_version,
            )

        # custom_prompt 会显著改变输出，数据库兜底缓存仅在无 custom_prompt 时启用。
        if not prompt_key:
            db_cached = await self._load_cached_recommendations_from_db(
                user_id=contact_id,
                message_id=int(latest_message.id),
                style=style_cache_key,
                candidate_count=candidate_limit,
            )
            if db_cached:
                set_recommendation_cache(
                    contact_id=contact_id,
                    latest_message_id=int(latest_message.id),
                    style=style_cache_key,
                    custom_prompt=prompt_key,
                    context_count=limit,
                    value={
                        "recommendations": db_cached.recommendations,
                        "model": db_cached.model,
                        "usage": db_cached.usage,
                        "recommendation_ids": db_cached.recommendation_ids,
                    },
                    mode=mode_key,
                    persona_profile_version=profile_version,
                )
                db_cached.mode = mode_key
                db_cached.profile_version = profile_version
                return db_cached

        query_text = self._build_query_text(messages, custom_prompt)
        archive_context = await ChatArchiveService(self.db).build_prompt_context(
            talker_id=contact_id,
            query=query_text,
            top_k=3,
        )

        config = await self._get_active_ai_config()

        recommendations: List[str]
        model_name = "fallback-template"
        usage: Dict[str, int] = {"prompt_tokens": 0, "completion_tokens": 0}
        provider_name: Optional[str] = None

        if config:
            provider_name = self._provider_to_str(config.provider)
            try:
                recommendations, model_name, usage = await self._generate_with_model(
                    config=config,
                    messages=messages,
                    style=style_key,
                    custom_prompt=custom_prompt,
                    persona=persona,
                    persona_profile=persona_profile,
                    archive_context=archive_context,
                )
            except Exception as exc:
                logger.exception("Generate recommendations via model failed: %s", exc)
                recommendations = self._build_fallback_recommendations(style_key, messages, custom_prompt)
                model_name = f"fallback:{config.model}"
                usage = {"prompt_tokens": 0, "completion_tokens": 0}
            finally:
                token_total = int(usage.get("prompt_tokens", 0) + usage.get("completion_tokens", 0))
                config.total_calls = int(config.total_calls or 0) + 1
                config.total_tokens = int(config.total_tokens or 0) + token_total
        else:
            recommendations = self._build_fallback_recommendations(style_key, messages, custom_prompt)

        cleaned_recommendations = self._normalize_recommendations(
            recommendations,
            style_key,
            limit_count=candidate_limit,
        )
        recommendation_ids = await self._save_recommendations(
            user_id=contact_id,
            message_id=latest_message.id,
            provider=provider_name,
            model=model_name,
            style=style_cache_key,
            recommendations=cleaned_recommendations,
        )
        await self.db.commit()

        set_recommendation_cache(
            contact_id=contact_id,
            latest_message_id=int(latest_message.id),
            style=style_cache_key,
            custom_prompt=prompt_key,
            context_count=limit,
            value={
                "recommendations": cleaned_recommendations,
                "model": model_name,
                "usage": usage,
                "recommendation_ids": recommendation_ids,
            },
            mode=mode_key,
            persona_profile_version=profile_version,
        )

        return RecommendationResult(
            recommendations=cleaned_recommendations,
            model=model_name,
            usage=usage,
            recommendation_ids=recommendation_ids,
            mode=mode_key,
            profile_version=profile_version,
        )

    async def _load_cached_recommendations_from_db(
        self,
        user_id: int,
        message_id: int,
        style: str,
        candidate_count: int = 3,
    ) -> Optional[RecommendationResult]:
        usage_result = await self.db.execute(
            select(AIRecommendationUsage)
            .where(
                AIRecommendationUsage.user_id == user_id,
                AIRecommendationUsage.message_id == message_id,
                AIRecommendationUsage.style == style,
            )
            .order_by(desc(AIRecommendationUsage.generated_at), desc(AIRecommendationUsage.id))
            .limit(1)
        )
        usage_row = usage_result.scalar_one_or_none()
        if not usage_row:
            return None

        raw_recs = usage_row.recommendations if isinstance(usage_row.recommendations, list) else []
        recommendations = [str(item).strip() for item in raw_recs if str(item).strip()]
        if not recommendations:
            return None

        rows_result = await self.db.execute(
            select(AIRecommendation)
            .where(
                AIRecommendation.user_id == user_id,
                AIRecommendation.message_id == message_id,
            )
            .order_by(desc(AIRecommendation.id))
            .limit(max(20, len(recommendations) * 5))
        )
        rec_rows = list(rows_result.scalars().all())
        if not rec_rows:
            return None

        # 通过文案匹配最近一批记录，尽量保持 recommendation_ids 可用于“采纳”接口。
        id_map: Dict[str, List[int]] = {}
        model_name = "cached-db"
        for row in rec_rows:
            text = (row.recommendation or "").strip()
            if not text:
                continue
            if row.model:
                model_name = row.model
            id_map.setdefault(text, []).append(int(row.id))

        selected_ids: List[int] = []
        for text in recommendations:
            candidates = id_map.get(text) or []
            if candidates:
                selected_ids.append(int(candidates.pop(0)))

        return RecommendationResult(
            recommendations=recommendations[:candidate_count],
            model=model_name,
            usage={"prompt_tokens": 0, "completion_tokens": 0},
            recommendation_ids=selected_ids[:candidate_count],
        )

    async def accept_recommendation(
        self,
        recommendation_id: int,
        selected_index: int,
        send_now: bool = False,
        edited_text: Optional[str] = None,
        dry_run: bool = False,
    ) -> Dict[str, Any]:
        recommendation = await self.db.get(AIRecommendation, recommendation_id)
        if not recommendation:
            raise ValueError("Recommendation not found")

        recommendation.is_accepted = True

        siblings_result = await self.db.execute(
            select(AIRecommendation)
            .where(
                AIRecommendation.user_id == recommendation.user_id,
                AIRecommendation.message_id == recommendation.message_id,
            )
            .order_by(AIRecommendation.id.asc())
        )
        siblings = list(siblings_result.scalars().all())
        sibling_texts = [item.recommendation for item in siblings if item.recommendation]

        selected = int(selected_index)
        if sibling_texts:
            if selected < 0:
                selected = 0
            if selected >= len(sibling_texts):
                selected = len(sibling_texts) - 1

        usage = AIRecommendationUsage(
            user_id=recommendation.user_id,
            message_id=recommendation.message_id,
            style=None,
            recommendations=sibling_texts or [recommendation.recommendation],
            selected_index=selected,
            is_accepted=True,
            accepted_at=datetime.now(),
        )
        self.db.add(usage)

        message = await self.db.get(Message, recommendation.message_id)
        if message:
            message.is_recommended = True

        await self.db.commit()
        sent_text = (edited_text or recommendation.recommendation or "").strip()
        return {
            "success": True,
            "recommendation_id": recommendation_id,
            "selected_index": selected,
            "sent": bool(send_now and not dry_run and sent_text),
            "send_now": bool(send_now),
            "dry_run": bool(dry_run),
            "sent_text": sent_text if (send_now or dry_run) else None,
        }

    async def _get_recent_messages(self, contact_id: int, count: int) -> List[Message]:
        contact = await self.db.get(WechatUser, contact_id)
        if not contact:
            return []

        query = (
            select(Message)
            .where(Message.talker_id == contact_id)
            .order_by(desc(Message.msg_time), desc(Message.id))
            .limit(count)
        )
        result = await self.db.execute(query)
        messages = list(result.scalars().all())
        return list(reversed(messages))

    async def _get_active_ai_config(self) -> Optional[AIConfig]:
        result = await self.db.execute(
            select(AIConfig)
            .where(AIConfig.is_active.is_(True))
            .order_by(AIConfig.updated_at.desc(), AIConfig.id.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def _get_active_persona(self) -> Optional[AIPersona]:
        result = await self.db.execute(
            select(AIPersona)
            .where(AIPersona.is_active.is_(True))
            .order_by(AIPersona.updated_at.desc(), AIPersona.id.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def _get_active_persona_profile(
        self,
        contact_id: int,
        persona_id: Optional[int],
    ) -> Optional[AIPersonaProfile]:
        if not persona_id:
            return None

        contact_result = await self.db.execute(
            select(AIPersonaProfile)
            .where(
                AIPersonaProfile.persona_id == persona_id,
                AIPersonaProfile.contact_id == contact_id,
            )
            .order_by(AIPersonaProfile.updated_at.desc(), AIPersonaProfile.id.desc())
            .limit(1)
        )
        contact_profile = contact_result.scalar_one_or_none()
        if contact_profile:
            return contact_profile

        global_result = await self.db.execute(
            select(AIPersonaProfile)
            .where(
                AIPersonaProfile.persona_id == persona_id,
                AIPersonaProfile.contact_id.is_(None),
            )
            .order_by(AIPersonaProfile.updated_at.desc(), AIPersonaProfile.id.desc())
            .limit(1)
        )
        return global_result.scalar_one_or_none()

    async def _generate_with_model(
        self,
        config: AIConfig,
        messages: List[Message],
        style: str,
        custom_prompt: Optional[str],
        persona: Optional[AIPersona],
        persona_profile: Optional[AIPersonaProfile],
        archive_context: str,
    ) -> Tuple[List[str], str, Dict[str, int]]:
        started = perf_counter()
        errors: List[str] = []
        trace_id = new_trace_id()

        system_prompt = self._build_system_prompt(style, custom_prompt, persona, persona_profile)
        user_prompt = self._build_user_prompt(messages, archive_context)
        provider_name = self._provider_to_str(config.provider)

        for base in self._build_base_candidates(config.base_url):
            url = f"{base}/chat/completions"
            response, request_errors = await self._request_with_fallback(
                method="POST",
                url=url,
                headers={
                    "Authorization": f"Bearer {config.api_key}",
                    "Content-Type": "application/json",
                },
                json_body={
                    "model": config.model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": float(config.temperature or 0.7),
                    "max_tokens": int(config.max_tokens or 300),
                    "stream": False,
                },
                timeout_seconds=float(config.timeout or 30),
                scene="recommendations",
                config_id=int(config.id) if config.id is not None else None,
                provider=provider_name,
                model=config.model,
                trace_id=trace_id,
            )

            if response is None:
                if request_errors:
                    errors.extend([f"{url} -> {item}" for item in request_errors])
                continue

            if response.status_code == 404:
                errors.append(f"{url} -> 404")
                continue

            if response.status_code >= 400:
                errors.append(f"{url} -> {response.status_code}: {self._extract_error_detail(response)}")
                continue

            payload = response.json() if response.content else {}
            content = self._extract_content_from_chat_completions(payload)
            recommendations = self._parse_recommendations(content)
            cleaned = self._normalize_recommendations(recommendations, style)

            usage_payload = payload.get("usage") if isinstance(payload, dict) else {}
            usage = {
                "prompt_tokens": int((usage_payload or {}).get("prompt_tokens") or 0),
                "completion_tokens": int((usage_payload or {}).get("completion_tokens") or 0),
            }
            model_name = (
                payload.get("model")
                if isinstance(payload, dict) and isinstance(payload.get("model"), str)
                else config.model
            )
            logger.info("AI recommendation generated in %dms", int((perf_counter() - started) * 1000))
            return cleaned, model_name, usage

        raise RuntimeError("; ".join(errors) if errors else "ai_call_failed")

    async def _save_recommendations(
        self,
        user_id: int,
        message_id: int,
        provider: Optional[str],
        model: str,
        style: str,
        recommendations: List[str],
    ) -> List[int]:
        saved_rows: List[AIRecommendation] = []
        for text in recommendations:
            row = AIRecommendation(
                message_id=message_id,
                user_id=user_id,
                provider=provider,
                model=model,
                recommendation=text,
                is_accepted=False,
            )
            self.db.add(row)
            saved_rows.append(row)

        usage_row = AIRecommendationUsage(
            user_id=user_id,
            message_id=message_id,
            style=style,
            recommendations=recommendations,
            selected_index=None,
            is_accepted=False,
        )
        self.db.add(usage_row)

        await self.db.flush()
        return [int(row.id) for row in saved_rows if row.id is not None]

    def _normalize_style(self, style: Optional[str]) -> str:
        value = (style or "friendly").strip().lower()
        if value not in self.STYLE_HINTS:
            return "friendly"
        return value

    def _normalize_mode(self, mode: Optional[str]) -> str:
        value = (mode or "recommend").strip().lower()
        if value not in {"recommend", "semi_auto", "auto"}:
            return "recommend"
        return value

    def _build_query_text(self, messages: List[Message], custom_prompt: Optional[str]) -> str:
        if custom_prompt and custom_prompt.strip():
            return custom_prompt.strip()
        for msg in reversed(messages):
            if not msg.is_self and msg.content and msg.content.strip():
                return msg.content.strip()
        return (messages[-1].content or "") if messages else ""

    def _build_system_prompt(
        self,
        style: str,
        custom_prompt: Optional[str],
        persona: Optional[AIPersona],
        persona_profile: Optional[AIPersonaProfile],
    ) -> str:
        lines = [
            "You are a WeChat reply assistant.",
            f"Style: {self.STYLE_HINTS.get(style, self.STYLE_HINTS['friendly'])}",
            "Output exactly 3 candidate replies.",
            "Each reply should be 15-80 characters and directly sendable.",
            "Avoid explanations and avoid repeating the same wording.",
        ]
        if persona:
            lines.append(f"Persona name: {persona.name}")
            lines.append(f"Persona description: {persona.description}")
            if persona.tone_examples:
                lines.append("Tone examples: " + "; ".join([str(x) for x in persona.tone_examples[:3]]))
            if persona.do_list:
                lines.append("Do: " + "; ".join([str(x) for x in persona.do_list[:5]]))
            if persona.dont_list:
                lines.append("Avoid: " + "; ".join([str(x) for x in persona.dont_list[:5]]))
        if persona_profile and isinstance(persona_profile.summary_json, dict):
            profile_summary = persona_profile.summary_json
            tone = profile_summary.get("tone")
            if isinstance(tone, str) and tone.strip():
                lines.append(f"Learned tone profile: {tone.strip()}")
            opening = profile_summary.get("opening_phrases")
            if isinstance(opening, list) and opening:
                lines.append("Preferred openings: " + "; ".join([str(x) for x in opening[:5]]))
            ending = profile_summary.get("ending_phrases")
            if isinstance(ending, list) and ending:
                lines.append("Preferred endings: " + "; ".join([str(x) for x in ending[:5]]))
            avg_len = profile_summary.get("avg_length")
            if isinstance(avg_len, (int, float)):
                lines.append(f"Preferred average length: {int(avg_len)} characters")
        if custom_prompt:
            lines.append(f"Extra requirement: {custom_prompt.strip()}")

        lines.append('Return strict JSON: {"recommendations": ["...", "...", "..."]}')
        return "\n".join(lines)

    def _build_user_prompt(self, messages: List[Message], archive_context: str) -> str:
        lines = ["Recent messages in chronological order:"]
        for msg in messages:
            role = "ME" if msg.is_self else "OTHER"
            time_str = msg.msg_time.strftime("%m-%d %H:%M") if msg.msg_time else "--"
            content = (msg.content or "").strip() or "[non-text]"
            content = re.sub(r"\s+", " ", content)
            lines.append(f"[{time_str}] {role}: {content}")

        if archive_context:
            lines.append("\nRelated long-term archive context:")
            lines.append(archive_context)

        lines.append("Now provide 3 best replies for the latest OTHER message.")
        return "\n".join(lines)

    def _build_fallback_recommendations(
        self,
        style: str,
        messages: List[Message],
        custom_prompt: Optional[str],
    ) -> List[str]:
        base = list(self.STYLE_FALLBACKS.get(style, self.STYLE_FALLBACKS["friendly"]))
        latest_other = None
        for msg in reversed(messages):
            if not msg.is_self and msg.content:
                latest_other = str(msg.content).strip()
                break

        if custom_prompt:
            prefix = custom_prompt.strip()[:20]
            base[0] = f"Got it, I will respond based on '{prefix}'."
        elif latest_other:
            focus = re.sub(r"\s+", " ", latest_other)[:24]
            base[0] = f"Got it, you mentioned '{focus}', I will confirm and reply soon."

        return base[:3]

    def _normalize_recommendations(self, items: List[str], style: str, limit_count: int = 3) -> List[str]:
        cleaned: List[str] = []
        seen = set()
        target_count = max(1, min(int(limit_count or 3), 5))

        for item in items or []:
            if not isinstance(item, str):
                continue
            text = item.strip()
            text = re.sub(r"^\s*[-*]\s*", "", text)
            text = re.sub(r"^\s*\d+[.)、\s-]*", "", text)
            text = re.sub(r"\s+", " ", text).strip()
            if not text:
                continue
            text = text[:120]
            if text in seen:
                continue
            seen.add(text)
            cleaned.append(text)
            if len(cleaned) >= target_count:
                break

        if len(cleaned) < target_count:
            for fallback in self.STYLE_FALLBACKS.get(style, self.STYLE_FALLBACKS["friendly"]):
                if fallback not in seen:
                    cleaned.append(fallback)
                    seen.add(fallback)
                if len(cleaned) >= target_count:
                    break

        return cleaned[:target_count]

    def _extract_content_from_chat_completions(self, payload: Any) -> str:
        if not isinstance(payload, dict):
            return ""
        choices = payload.get("choices")
        if not isinstance(choices, list) or not choices:
            return ""
        first = choices[0] if isinstance(choices[0], dict) else {}
        message = first.get("message") if isinstance(first, dict) else {}
        content = message.get("content") if isinstance(message, dict) else ""
        if isinstance(content, str):
            return content.strip()
        if isinstance(content, list):
            parts: List[str] = []
            for item in content:
                if isinstance(item, dict) and isinstance(item.get("text"), str):
                    parts.append(item.get("text"))
            return "\n".join(parts).strip()
        return ""

    def _parse_recommendations(self, content: str) -> List[str]:
        if not content:
            return []

        direct_json = self._try_parse_json_block(content)
        if direct_json:
            return direct_json

        lines = [line.strip() for line in content.splitlines() if line.strip()]
        parsed: List[str] = []
        for line in lines:
            normalized = re.sub(r"^\s*[-*]\s*", "", line)
            normalized = re.sub(r"^\s*\d+[.)、\s-]*", "", normalized).strip()
            if normalized:
                parsed.append(normalized)
        return parsed

    def _try_parse_json_block(self, content: str) -> List[str]:
        try:
            payload = json.loads(content)
            if isinstance(payload, dict) and isinstance(payload.get("recommendations"), list):
                return [str(item) for item in payload["recommendations"] if isinstance(item, str)]
        except Exception:
            pass

        match = re.search(r"```json\s*(\{.*?\})\s*```", content, re.S | re.I)
        if not match:
            match = re.search(r"(\{[\s\S]*\"recommendations\"[\s\S]*\})", content)
        if not match:
            return []
        try:
            payload = json.loads(match.group(1))
            if isinstance(payload, dict) and isinstance(payload.get("recommendations"), list):
                return [str(item) for item in payload["recommendations"] if isinstance(item, str)]
        except Exception:
            return []
        return []

    async def _request_with_fallback(
        self,
        method: str,
        url: str,
        headers: Dict[str, str],
        json_body: Optional[Dict[str, Any]] = None,
        timeout_seconds: float = 30.0,
        scene: str = "recommendations",
        config_id: Optional[int] = None,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        trace_id: Optional[str] = None,
    ) -> Tuple[Optional[httpx.Response], List[str]]:
        attempts = [
            {
                "label": "default",
                "kwargs": {"timeout": timeout_seconds, "follow_redirects": True, "trust_env": True},
            },
            {
                "label": "ipv4",
                "kwargs": {
                    "timeout": timeout_seconds,
                    "follow_redirects": True,
                    "trust_env": True,
                    "transport": httpx.AsyncHTTPTransport(local_address="0.0.0.0", retries=1),
                },
            },
            {
                "label": "ipv4_no_env",
                "kwargs": {
                    "timeout": timeout_seconds,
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
                "User-Agent": "AutoWeChatV2/ai-recommend",
            }
            try:
                async with httpx.AsyncClient(**kwargs) as client:
                    request_kwargs: Dict[str, Any] = {
                        "headers": request_headers
                    }
                    if json_body is not None:
                        request_kwargs["json"] = json_body
                    response = await client.request(method, url, **request_kwargs)
                    await write_ai_call_log(
                        self.db,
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
                        error_message=None if response.status_code < 400 else self._extract_error_detail(response),
                        duration_ms=int((perf_counter() - started) * 1000),
                    )
                    return response, network_errors
            except httpx.TimeoutException:
                network_errors.append(f"{label}=timeout")
                await write_ai_call_log(
                    self.db,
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
                    self.db,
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
                    self.db,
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

    def _build_base_candidates(self, base_url: str) -> List[str]:
        base = (base_url or "").strip().rstrip("/")
        if not base:
            return []
        candidates = [base]
        if base.endswith("/v1"):
            candidates.append(base[:-3].rstrip("/"))
        else:
            candidates.append(base + "/v1")
        deduped: List[str] = []
        for item in candidates:
            if item and item not in deduped:
                deduped.append(item)
        return deduped

    def _extract_error_detail(self, response: httpx.Response) -> str:
        try:
            payload = response.json()
            if isinstance(payload, dict):
                error = payload.get("error")
                if isinstance(error, dict) and isinstance(error.get("message"), str):
                    return error.get("message")
        except Exception:
            pass
        return response.text or "unknown_error"

    def _provider_to_str(self, provider: Any) -> str:
        if provider is None:
            return ""
        value = getattr(provider, "value", None)
        if isinstance(value, str):
            return value
        if isinstance(provider, str):
            return provider
        return str(provider)
