import json
import logging
import re
from dataclasses import dataclass
from datetime import datetime
from time import perf_counter
from typing import Any, Dict, List, Optional, Tuple

import httpx
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    AIConfig,
    ChatArchiveChunk,
    ChatArchiveKeyword,
    ChatArchiveMemory,
    Message,
    WechatUser,
)
from app.services.ai_call_log_service import new_trace_id, write_ai_call_log

logger = logging.getLogger(__name__)


@dataclass
class ArchiveBuildResult:
    talker_id: int
    processed_messages: int
    chunks_created: int
    memories_created: int
    keywords_upserted: int
    used_ai: bool


class ChatArchiveService:
    STOPWORDS = {
        "this",
        "that",
        "with",
        "have",
        "from",
        "will",
        "just",
        "then",
        "okay",
        "good",
        "thanks",
    }

    def __init__(self, db: AsyncSession):
        self.db = db

    async def rebuild_archive(
        self,
        talker_id: int,
        chunk_size: int = 100,
        max_chars: int = 4000,
        force: bool = False,
    ) -> ArchiveBuildResult:
        user = await self.db.get(WechatUser, talker_id)
        if not user:
            raise ValueError("talker not found")

        messages = await self._query_messages(talker_id)
        if not messages:
            raise ValueError("no messages to archive")

        # Rebuild means full overwrite; keep behavior deterministic.
        if force:
            await self._clear_archive(talker_id)
        else:
            await self._clear_archive(talker_id)

        chunks = self._split_messages(messages, chunk_size=chunk_size, max_chars=max_chars)
        config = await self._get_active_ai_config()

        inserted_chunks: List[ChatArchiveChunk] = []
        used_ai = False
        for chunk_messages in chunks:
            payload, ai_used = await self._summarize_chunk(chunk_messages, config)
            used_ai = used_ai or ai_used

            row = ChatArchiveChunk(
                talker_id=talker_id,
                start_time=chunk_messages[0].msg_time,
                end_time=chunk_messages[-1].msg_time,
                message_count=len(chunk_messages),
                source_msg_start_id=chunk_messages[0].id,
                source_msg_end_id=chunk_messages[-1].id,
                summary_text=payload.get("summary"),
                summary_json=payload,
                keywords=payload.get("keywords") or [],
                version=1,
            )
            self.db.add(row)
            inserted_chunks.append(row)

        await self.db.flush()
        memory = await self._rebuild_memory(talker_id)
        keyword_count = await self._rebuild_keywords(talker_id, memory_id=memory.id if memory else None)
        await self.db.commit()

        return ArchiveBuildResult(
            talker_id=talker_id,
            processed_messages=len(messages),
            chunks_created=len(inserted_chunks),
            memories_created=1 if memory else 0,
            keywords_upserted=keyword_count,
            used_ai=used_ai,
        )

    async def incremental_archive(
        self,
        talker_id: int,
        chunk_size: int = 100,
        max_chars: int = 4000,
    ) -> ArchiveBuildResult:
        user = await self.db.get(WechatUser, talker_id)
        if not user:
            raise ValueError("talker not found")

        last_end_id = await self.db.scalar(
            select(func.max(ChatArchiveChunk.source_msg_end_id)).where(ChatArchiveChunk.talker_id == talker_id)
        )
        if last_end_id is None:
            return await self.rebuild_archive(
                talker_id=talker_id,
                chunk_size=chunk_size,
                max_chars=max_chars,
                force=True,
            )

        messages = await self._query_messages(talker_id=talker_id, min_message_id=int(last_end_id))
        if not messages:
            return ArchiveBuildResult(
                talker_id=talker_id,
                processed_messages=0,
                chunks_created=0,
                memories_created=0,
                keywords_upserted=0,
                used_ai=False,
            )

        chunks = self._split_messages(messages, chunk_size=chunk_size, max_chars=max_chars)
        config = await self._get_active_ai_config()
        used_ai = False

        for chunk_messages in chunks:
            payload, ai_used = await self._summarize_chunk(chunk_messages, config)
            used_ai = used_ai or ai_used
            self.db.add(
                ChatArchiveChunk(
                    talker_id=talker_id,
                    start_time=chunk_messages[0].msg_time,
                    end_time=chunk_messages[-1].msg_time,
                    message_count=len(chunk_messages),
                    source_msg_start_id=chunk_messages[0].id,
                    source_msg_end_id=chunk_messages[-1].id,
                    summary_text=payload.get("summary"),
                    summary_json=payload,
                    keywords=payload.get("keywords") or [],
                    version=1,
                )
            )

        await self.db.flush()
        memory = await self._rebuild_memory(talker_id)
        keyword_count = await self._rebuild_keywords(talker_id, memory_id=memory.id if memory else None)
        await self.db.commit()

        return ArchiveBuildResult(
            talker_id=talker_id,
            processed_messages=len(messages),
            chunks_created=len(chunks),
            memories_created=1 if memory else 0,
            keywords_upserted=keyword_count,
            used_ai=used_ai,
        )

    async def get_latest_memory(self, talker_id: int) -> Optional[ChatArchiveMemory]:
        result = await self.db.execute(
            select(ChatArchiveMemory)
            .where(ChatArchiveMemory.talker_id == talker_id)
            .order_by(ChatArchiveMemory.period_end.desc(), ChatArchiveMemory.id.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def get_keywords(self, talker_id: int, limit: int = 30) -> List[ChatArchiveKeyword]:
        result = await self.db.execute(
            select(ChatArchiveKeyword)
            .where(ChatArchiveKeyword.talker_id == talker_id)
            .order_by(ChatArchiveKeyword.weight.desc(), ChatArchiveKeyword.last_seen_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def retrieve_context(
        self,
        talker_id: int,
        query: str,
        top_k: int = 3,
    ) -> List[Dict[str, Any]]:
        result = await self.db.execute(
            select(ChatArchiveChunk)
            .where(ChatArchiveChunk.talker_id == talker_id)
            .order_by(ChatArchiveChunk.end_time.desc(), ChatArchiveChunk.id.desc())
            .limit(300)
        )
        chunks = list(result.scalars().all())
        if not chunks:
            return []

        query_tokens = self._extract_keywords(query)
        if query and query.strip():
            query_tokens.append(query.strip().lower())
        query_tokens = [token for token in query_tokens if token]

        scored: List[Dict[str, Any]] = []
        for rank, chunk in enumerate(chunks):
            summary_text = (chunk.summary_text or "").lower()
            chunk_keywords = chunk.keywords if isinstance(chunk.keywords, list) else []
            chunk_keyword_strs = [str(item).lower() for item in chunk_keywords]

            score = 0.0
            for token in query_tokens:
                if token in summary_text:
                    score += 2.0
                if any(token in kw or kw in token for kw in chunk_keyword_strs):
                    score += 1.5

            if query and query.lower() in summary_text:
                score += 2.0

            score += max(0.0, 0.3 - rank * 0.001)

            if score > 0:
                scored.append(
                    {
                        "chunk_id": chunk.id,
                        "score": round(score, 4),
                        "start_time": chunk.start_time,
                        "end_time": chunk.end_time,
                        "summary": chunk.summary_text or "",
                        "keywords": [str(item) for item in chunk_keywords[:10]],
                    }
                )

        scored.sort(key=lambda item: item["score"], reverse=True)
        return scored[:top_k]

    async def build_prompt_context(self, talker_id: int, query: str, top_k: int = 3) -> str:
        chunks = await self.retrieve_context(talker_id=talker_id, query=query, top_k=top_k)
        if not chunks:
            return ""

        memory = await self.get_latest_memory(talker_id)
        lines: List[str] = []
        if memory and isinstance(memory.memory_json, dict):
            memory_json = memory.memory_json
            lines.append("Long-term memory:")
            highlights = memory_json.get("highlights") or []
            topics = memory_json.get("ongoing_topics") or []
            prefs = memory_json.get("preferences") or []
            if highlights:
                lines.append(f"- highlights: {'; '.join([str(item) for item in highlights[:3]])}")
            if topics:
                lines.append(f"- ongoing topics: {'; '.join([str(item) for item in topics[:5]])}")
            if prefs:
                lines.append(f"- preferences: {'; '.join([str(item) for item in prefs[:5]])}")

        lines.append("Relevant archive chunks:")
        for idx, item in enumerate(chunks, start=1):
            start = item["start_time"].strftime("%m-%d %H:%M")
            end = item["end_time"].strftime("%m-%d %H:%M")
            keywords = ", ".join(item["keywords"][:6]) if item["keywords"] else "none"
            lines.append(f"{idx}. [{start}~{end}] {item['summary']} (keywords: {keywords})")

        return "\n".join(lines)

    async def _query_messages(self, talker_id: int, min_message_id: Optional[int] = None) -> List[Message]:
        query = (
            select(Message)
            .where(Message.talker_id == talker_id)
            .order_by(Message.msg_time.asc(), Message.id.asc())
        )
        if min_message_id is not None:
            query = query.where(Message.id > min_message_id)

        result = await self.db.execute(query)
        return list(result.scalars().all())

    def _split_messages(self, messages: List[Message], chunk_size: int, max_chars: int) -> List[List[Message]]:
        chunks: List[List[Message]] = []
        current: List[Message] = []
        current_chars = 0

        for message in messages:
            content_len = len((message.content or "").strip())
            next_size = len(current) + 1
            next_chars = current_chars + content_len

            if current and (next_size > chunk_size or next_chars > max_chars):
                chunks.append(current)
                current = []
                current_chars = 0

            current.append(message)
            current_chars += content_len

        if current:
            chunks.append(current)
        return chunks

    async def _summarize_chunk(
        self,
        messages: List[Message],
        config: Optional[AIConfig],
    ) -> Tuple[Dict[str, Any], bool]:
        if config:
            try:
                payload = await self._summarize_chunk_with_ai(messages, config)
                return self._normalize_summary_payload(payload, messages), True
            except Exception as exc:
                logger.warning("Summarize chunk with AI failed, fallback used: %s", exc)

        return self._fallback_summary(messages), False

    async def _summarize_chunk_with_ai(self, messages: List[Message], config: AIConfig) -> Dict[str, Any]:
        system_prompt = (
            "You are a chat archive assistant. Compress messages into JSON with keys: "
            "summary, keywords, facts, todos, preferences, mood."
            "keywords should be 5-12 items. summary should be under 120 chars."
        )
        trace_id = new_trace_id()
        provider_name = self._provider_to_str(config.provider)

        user_lines = ["Messages in chronological order:"]
        for msg in messages:
            role = "ME" if msg.is_self else "OTHER"
            time_str = msg.msg_time.strftime("%m-%d %H:%M") if msg.msg_time else "--"
            content = (msg.content or "").strip() or "[non-text]"
            content = re.sub(r"\s+", " ", content)
            user_lines.append(f"[{time_str}] {role}: {content}")
        user_lines.append("Output JSON only.")
        user_prompt = "\n".join(user_lines)

        errors: List[str] = []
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
                    "temperature": 0.2,
                    "max_tokens": 800,
                    "stream": False,
                },
                timeout_seconds=float(config.timeout or 30),
                scene="archive",
                config_id=int(config.id) if config.id is not None else None,
                provider=provider_name,
                model=config.model,
                trace_id=trace_id,
            )

            if response is None:
                errors.extend(request_errors)
                continue
            if response.status_code == 404:
                errors.append("404")
                continue
            if response.status_code >= 400:
                errors.append(f"{response.status_code}:{self._extract_error_detail(response)}")
                continue

            payload = response.json() if response.content else {}
            content = self._extract_content_from_chat_completions(payload)
            parsed = self._parse_json_payload(content)
            if parsed:
                return parsed
            errors.append("invalid_json_payload")

        raise RuntimeError("; ".join(errors) if errors else "archive_ai_request_failed")

    def _fallback_summary(self, messages: List[Message]) -> Dict[str, Any]:
        all_text = "\n".join([(msg.content or "") for msg in messages if msg.content])
        keywords = self._extract_keywords(all_text)

        first_text = ""
        last_text = ""
        for msg in messages:
            if msg.content and not first_text:
                first_text = msg.content.strip()
            if msg.content:
                last_text = msg.content.strip()

        first_text = re.sub(r"\s+", " ", first_text)[:50] if first_text else "no obvious opener"
        last_text = re.sub(r"\s+", " ", last_text)[:50] if last_text else "no obvious close"

        return {
            "summary": f"This chunk starts around '{first_text}' and ends around '{last_text}'.",
            "keywords": keywords[:10],
            "facts": [],
            "todos": [],
            "preferences": [],
            "mood": "neutral",
        }

    async def _rebuild_memory(self, talker_id: int) -> Optional[ChatArchiveMemory]:
        result = await self.db.execute(
            select(ChatArchiveChunk)
            .where(ChatArchiveChunk.talker_id == talker_id)
            .order_by(ChatArchiveChunk.start_time.asc(), ChatArchiveChunk.id.asc())
        )
        chunks = list(result.scalars().all())
        if not chunks:
            return None

        await self.db.execute(delete(ChatArchiveMemory).where(ChatArchiveMemory.talker_id == talker_id))

        summary_texts = [chunk.summary_text for chunk in chunks if chunk.summary_text]
        keyword_pool: List[str] = []
        for chunk in chunks:
            if isinstance(chunk.keywords, list):
                keyword_pool.extend([str(item) for item in chunk.keywords if isinstance(item, str)])

        topic_counts: Dict[str, int] = {}
        for keyword in keyword_pool:
            normalized = self._normalize_keyword(keyword)
            if not normalized:
                continue
            topic_counts[normalized] = topic_counts.get(normalized, 0) + 1

        top_topics = [item[0] for item in sorted(topic_counts.items(), key=lambda pair: pair[1], reverse=True)[:8]]
        highlights = [text[:120] for text in summary_texts[-5:]]

        memory_json = {
            "relationship_state": "active" if len(chunks) >= 3 else "warming",
            "ongoing_topics": top_topics[:6],
            "open_loops": [],
            "preferences": [],
            "highlights": highlights,
        }

        memory = ChatArchiveMemory(
            talker_id=talker_id,
            period_type="all",
            period_start=chunks[0].start_time,
            period_end=chunks[-1].end_time,
            memory_json=memory_json,
            chunk_ids=[chunk.id for chunk in chunks if chunk.id is not None],
            version=1,
        )
        self.db.add(memory)
        await self.db.flush()
        return memory

    async def _rebuild_keywords(self, talker_id: int, memory_id: Optional[int]) -> int:
        await self.db.execute(delete(ChatArchiveKeyword).where(ChatArchiveKeyword.talker_id == talker_id))

        result = await self.db.execute(
            select(ChatArchiveChunk)
            .where(ChatArchiveChunk.talker_id == talker_id)
            .order_by(ChatArchiveChunk.end_time.desc(), ChatArchiveChunk.id.desc())
        )
        chunks = list(result.scalars().all())
        if not chunks:
            return 0

        aggregate: Dict[str, Dict[str, Any]] = {}
        for chunk in chunks:
            chunk_keywords = chunk.keywords if isinstance(chunk.keywords, list) else []
            if not chunk_keywords and chunk.summary_text:
                chunk_keywords = self._extract_keywords(chunk.summary_text)[:8]

            for kw in chunk_keywords:
                keyword = str(kw).strip()
                normalized = self._normalize_keyword(keyword)
                if not normalized:
                    continue
                item = aggregate.get(normalized)
                if item is None:
                    aggregate[normalized] = {
                        "keyword": keyword,
                        "normalized_keyword": normalized,
                        "weight": 1.0,
                        "last_seen_at": chunk.end_time,
                        "chunk_id": chunk.id,
                    }
                else:
                    item["weight"] += 1.0
                    if item["last_seen_at"] is None or (chunk.end_time and chunk.end_time > item["last_seen_at"]):
                        item["last_seen_at"] = chunk.end_time

        rows = sorted(aggregate.values(), key=lambda item: item["weight"], reverse=True)[:120]
        for row in rows:
            self.db.add(
                ChatArchiveKeyword(
                    talker_id=talker_id,
                    chunk_id=row["chunk_id"],
                    memory_id=memory_id,
                    keyword=row["keyword"],
                    normalized_keyword=row["normalized_keyword"],
                    weight=float(row["weight"]),
                    last_seen_at=row["last_seen_at"],
                )
            )
        await self.db.flush()
        return len(rows)

    async def _clear_archive(self, talker_id: int) -> None:
        await self.db.execute(delete(ChatArchiveKeyword).where(ChatArchiveKeyword.talker_id == talker_id))
        await self.db.execute(delete(ChatArchiveMemory).where(ChatArchiveMemory.talker_id == talker_id))
        await self.db.execute(delete(ChatArchiveChunk).where(ChatArchiveChunk.talker_id == talker_id))
        await self.db.flush()

    async def _get_active_ai_config(self) -> Optional[AIConfig]:
        result = await self.db.execute(
            select(AIConfig)
            .where(AIConfig.is_active.is_(True))
            .order_by(AIConfig.updated_at.desc(), AIConfig.id.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    def _normalize_summary_payload(self, payload: Dict[str, Any], messages: List[Message]) -> Dict[str, Any]:
        summary = str(payload.get("summary") or "").strip()
        if not summary:
            summary = self._fallback_summary(messages)["summary"]

        keywords_raw = payload.get("keywords")
        keywords: List[str] = []
        if isinstance(keywords_raw, list):
            keywords = [str(item).strip() for item in keywords_raw if str(item).strip()]
        if not keywords:
            all_text = "\n".join([(msg.content or "") for msg in messages if msg.content])
            keywords = self._extract_keywords(all_text)

        return {
            "summary": summary[:200],
            "keywords": keywords[:12],
            "facts": payload.get("facts") if isinstance(payload.get("facts"), list) else [],
            "todos": payload.get("todos") if isinstance(payload.get("todos"), list) else [],
            "preferences": payload.get("preferences") if isinstance(payload.get("preferences"), list) else [],
            "mood": str(payload.get("mood") or "neutral"),
        }

    def _extract_keywords(self, text: str) -> List[str]:
        if not text:
            return []
        candidates = re.findall(r"[\u4e00-\u9fff]{2,8}|[A-Za-z0-9_]{3,}", text)
        counts: Dict[str, int] = {}
        for token in candidates:
            normalized = self._normalize_keyword(token)
            if not normalized:
                continue
            if normalized in self.STOPWORDS:
                continue
            counts[normalized] = counts.get(normalized, 0) + 1
        return [item[0] for item in sorted(counts.items(), key=lambda pair: pair[1], reverse=True)[:20]]

    def _normalize_keyword(self, keyword: str) -> str:
        value = (keyword or "").strip().lower()
        value = re.sub(r"\s+", "", value)
        value = re.sub(r"[^\u4e00-\u9fffa-z0-9_]", "", value)
        if len(value) < 2:
            return ""
        return value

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

    def _parse_json_payload(self, content: str) -> Dict[str, Any]:
        if not content:
            return {}
        try:
            payload = json.loads(content)
            if isinstance(payload, dict):
                return payload
        except Exception:
            pass

        match = re.search(r"```json\s*(\{.*?\})\s*```", content, re.S | re.I)
        if not match:
            match = re.search(r"(\{[\s\S]*\})", content)
        if not match:
            return {}
        try:
            payload = json.loads(match.group(1))
            if isinstance(payload, dict):
                return payload
        except Exception:
            return {}
        return {}

    async def _request_with_fallback(
        self,
        method: str,
        url: str,
        headers: Dict[str, str],
        json_body: Optional[Dict[str, Any]] = None,
        timeout_seconds: float = 30.0,
        scene: str = "archive",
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
                "User-Agent": "AutoWeChatV2/chat-archive",
            }
            try:
                async with httpx.AsyncClient(**kwargs) as client:
                    request_kwargs: Dict[str, Any] = {
                        "headers": request_headers
                    }
                    if json_body is not None:
                        request_kwargs["json"] = json_body
                    response = await client.request(method, url, **request_kwargs)
                    duration_ms = int((perf_counter() - started) * 1000)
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
                        duration_ms=duration_ms,
                    )
                    return response, network_errors
            except httpx.TimeoutException:
                network_errors.append(f"{label}=timeout")
                duration_ms = int((perf_counter() - started) * 1000)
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
                    duration_ms=duration_ms,
                )
            except httpx.ConnectError as exc:
                network_errors.append(f"{label}=connect_error: {exc}")
                duration_ms = int((perf_counter() - started) * 1000)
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
                    duration_ms=duration_ms,
                )
            except Exception as exc:
                network_errors.append(f"{label}=error: {exc}")
                duration_ms = int((perf_counter() - started) * 1000)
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
                    duration_ms=duration_ms,
                )
        return None, network_errors

    def _provider_to_str(self, provider: Any) -> str:
        if provider is None:
            return ""
        value = getattr(provider, "value", None)
        if isinstance(value, str):
            return value
        if isinstance(provider, str):
            return provider
        return str(provider)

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
