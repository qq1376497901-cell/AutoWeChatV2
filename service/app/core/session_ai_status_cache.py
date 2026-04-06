from datetime import date, datetime, timedelta
from threading import Lock
from typing import Dict, List, Optional, Set, Tuple

_LOCK = Lock()

_SESSION_STATS_CACHE: Dict[int, Dict[str, int]] = {}
_COMPLETE_IDS: Set[int] = set()
_UPDATED_AT: Optional[datetime] = None
_CACHE_DATE: Optional[date] = None
_TTL_SECONDS = 120


def _ensure_current_day_locked() -> None:
    global _CACHE_DATE
    today = date.today()
    if _CACHE_DATE == today:
        return
    _SESSION_STATS_CACHE.clear()
    _COMPLETE_IDS.clear()
    _CACHE_DATE = today
    global _UPDATED_AT
    _UPDATED_AT = None


def get_cached_session_stats(session_ids: List[int]) -> Tuple[Dict[int, Dict[str, int]], List[int]]:
    now = datetime.now()
    with _LOCK:
        _ensure_current_day_locked()
        updated_at = _UPDATED_AT
        expired = updated_at is None or (now - updated_at) > timedelta(seconds=_TTL_SECONDS)
        if expired:
            return {}, list(session_ids)

        cached: Dict[int, Dict[str, int]] = {}
        missing: List[int] = []
        for session_id in session_ids:
            if session_id in _COMPLETE_IDS and session_id in _SESSION_STATS_CACHE:
                cached[session_id] = dict(_SESSION_STATS_CACHE[session_id])
            else:
                missing.append(session_id)
        return cached, missing


def set_cached_session_stats(stats_map: Dict[int, Dict[str, int]]) -> None:
    if not stats_map:
        return
    with _LOCK:
        _ensure_current_day_locked()
        for session_id, stats in stats_map.items():
            _SESSION_STATS_CACHE[session_id] = {
                "today_count": int(stats.get("today_count", 0)),
                "yesterday_count": int(stats.get("yesterday_count", 0)),
                "last_7days_count": int(stats.get("last_7days_count", 0)),
            }
            _COMPLETE_IDS.add(session_id)
        global _UPDATED_AT
        _UPDATED_AT = datetime.now()


def bump_session_stats_by_message(session_id: int, msg_time: datetime) -> None:
    if not session_id or msg_time is None:
        return

    now = datetime.now()
    today = now.date()
    yesterday = today - timedelta(days=1)
    seven_days_ago = today - timedelta(days=7)
    msg_date = msg_time.date()

    with _LOCK:
        _ensure_current_day_locked()

        if session_id not in _SESSION_STATS_CACHE:
            # 未建立完整快照前仅做占位，不纳入 complete 集合，避免脏读。
            _SESSION_STATS_CACHE[session_id] = {
                "today_count": 0,
                "yesterday_count": 0,
                "last_7days_count": 0,
            }

        stats = _SESSION_STATS_CACHE[session_id]
        if msg_date == today:
            stats["today_count"] = int(stats.get("today_count", 0)) + 1
        if msg_date == yesterday:
            stats["yesterday_count"] = int(stats.get("yesterday_count", 0)) + 1
        if msg_date >= seven_days_ago:
            stats["last_7days_count"] = int(stats.get("last_7days_count", 0)) + 1

        global _UPDATED_AT
        _UPDATED_AT = now


def clear_session_stats_cache() -> None:
    with _LOCK:
        _SESSION_STATS_CACHE.clear()
        _COMPLETE_IDS.clear()
        global _UPDATED_AT, _CACHE_DATE
        _UPDATED_AT = None
        _CACHE_DATE = None
