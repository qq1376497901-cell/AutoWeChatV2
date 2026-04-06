import json
import logging
from typing import Any, Dict, Optional
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AICallLog

logger = logging.getLogger(__name__)

MAX_RESPONSE_TEXT_LEN = 65535


def new_trace_id() -> str:
    return uuid4().hex


def _truncate_text(value: Optional[str], limit: int = MAX_RESPONSE_TEXT_LEN) -> Optional[str]:
    if value is None:
        return None
    if len(value) <= limit:
        return value
    return value[:limit]


def _safe_json(value: Optional[Any]) -> Optional[Dict[str, Any]]:
    if value is None:
        return None
    if isinstance(value, dict):
        candidate: Dict[str, Any] = value
    else:
        candidate = {"value": value}

    try:
        json.dumps(candidate, ensure_ascii=False)
        return candidate
    except Exception:
        return {"_raw": str(value)}


async def write_ai_call_log(
    db: Optional[AsyncSession],
    *,
    trace_id: str,
    scene: str,
    config_id: Optional[int],
    provider: Optional[str],
    model: Optional[str],
    url: str,
    method: str,
    attempt_label: str,
    attempt_index: int,
    request_headers_json: Optional[Dict[str, Any]],
    request_body_json: Optional[Dict[str, Any]],
    response_status_code: Optional[int],
    response_headers_json: Optional[Dict[str, Any]],
    response_body_text: Optional[str],
    success: bool,
    error_message: Optional[str],
    duration_ms: Optional[int],
) -> None:
    if db is None:
        return

    try:
        row = AICallLog(
            trace_id=trace_id,
            scene=scene,
            config_id=config_id,
            provider=provider,
            model=model,
            url=url,
            method=method.upper(),
            attempt_label=attempt_label,
            attempt_index=attempt_index,
            request_headers_json=_safe_json(request_headers_json),
            request_body_json=_safe_json(request_body_json),
            response_status_code=response_status_code,
            response_headers_json=_safe_json(response_headers_json),
            response_body_text=_truncate_text(response_body_text),
            success=success,
            error_message=_truncate_text(error_message, limit=2000),
            duration_ms=duration_ms,
        )
        db.add(row)
    except Exception as exc:
        logger.warning("write_ai_call_log failed: %s", exc)
