from datetime import datetime, timedelta
from threading import Lock
from typing import Dict, List, Optional, Tuple

_LOCK = Lock()
_CHATROOM_NAME_MAP: Dict[str, str] = {}
_UPDATED_AT: Optional[datetime] = None
_TTL_SECONDS = 600


def build_chatroom_name_map(chatrooms: List[dict]) -> Dict[str, str]:
    mapping: Dict[str, str] = {}
    for item in chatrooms or []:
        if not isinstance(item, dict):
            continue
        user_name = item.get("userName") or item.get("user_name")
        nick_name = item.get("nickName") or item.get("nick_name")
        if isinstance(user_name, str) and user_name and isinstance(nick_name, str) and nick_name.strip():
            mapping[user_name] = nick_name.strip()
    return mapping


def get_chatroom_name_map() -> Tuple[Dict[str, str], bool]:
    with _LOCK:
        snapshot = dict(_CHATROOM_NAME_MAP)
        updated_at = _UPDATED_AT

    expired = updated_at is None or (datetime.now() - updated_at) > timedelta(seconds=_TTL_SECONDS)
    return snapshot, expired


def set_chatroom_name_map(mapping: Dict[str, str]) -> None:
    with _LOCK:
        _CHATROOM_NAME_MAP.clear()
        _CHATROOM_NAME_MAP.update(mapping or {})
        global _UPDATED_AT
        _UPDATED_AT = datetime.now()


def clear_chatroom_name_cache() -> None:
    with _LOCK:
        _CHATROOM_NAME_MAP.clear()
        global _UPDATED_AT
        _UPDATED_AT = None
