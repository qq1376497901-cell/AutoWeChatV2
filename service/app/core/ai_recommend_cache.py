from datetime import datetime, timedelta
from threading import Lock
from typing import Any, Dict, Optional, Tuple

_LOCK = Lock()
_CACHE: Dict[Tuple[int, int, str, str, int, str, int], Dict[str, Any]] = {}
_TTL_SECONDS = 7200
_MAX_ITEMS = 3000


def _build_key(
    contact_id: int,
    latest_message_id: int,
    style: str,
    custom_prompt: str,
    context_count: int,
    mode: str = "recommend",
    persona_profile_version: int = 0,
) -> Tuple[int, int, str, str, int, str, int]:
    return (
        int(contact_id),
        int(latest_message_id),
        style.strip().lower(),
        custom_prompt.strip(),
        int(context_count),
        (mode or "recommend").strip().lower(),
        int(persona_profile_version or 0),
    )


def get_recommendation_cache(
    contact_id: int,
    latest_message_id: int,
    style: str,
    custom_prompt: str,
    context_count: int,
    mode: str = "recommend",
    persona_profile_version: int = 0,
) -> Optional[Dict[str, Any]]:
    now = datetime.now()
    key = _build_key(
        contact_id,
        latest_message_id,
        style,
        custom_prompt,
        context_count,
        mode,
        persona_profile_version,
    )
    with _LOCK:
        item = _CACHE.get(key)
        if not item:
            return None
        if (now - item["updated_at"]) > timedelta(seconds=_TTL_SECONDS):
            _CACHE.pop(key, None)
            return None
        return dict(item["value"])


def set_recommendation_cache(
    contact_id: int,
    latest_message_id: int,
    style: str,
    custom_prompt: str,
    context_count: int,
    value: Dict[str, Any],
    mode: str = "recommend",
    persona_profile_version: int = 0,
) -> None:
    now = datetime.now()
    key = _build_key(
        contact_id,
        latest_message_id,
        style,
        custom_prompt,
        context_count,
        mode,
        persona_profile_version,
    )
    with _LOCK:
        if len(_CACHE) >= _MAX_ITEMS:
            # 简单淘汰最旧 10%
            sorted_items = sorted(_CACHE.items(), key=lambda kv: kv[1]["updated_at"])
            remove_count = max(1, int(_MAX_ITEMS * 0.1))
            for old_key, _ in sorted_items[:remove_count]:
                _CACHE.pop(old_key, None)

        _CACHE[key] = {
            "updated_at": now,
            "value": dict(value),
        }


def clear_recommendation_cache() -> None:
    with _LOCK:
        _CACHE.clear()
