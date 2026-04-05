from pathlib import Path
from typing import List
from functools import lru_cache
import os


def _default_database_url() -> str:
    """
    默认使用本机可写目录，避免网络盘/映射盘上的 SQLite I/O 问题。
    可通过环境变量 DATABASE_URL 覆盖。
    """
    temp_dir = os.getenv("TEMP") or os.getenv("TMP")
    if temp_dir:
        db_path = Path(temp_dir) / "AutoWeChatV2" / "app.db"
    else:
        # fallback: service/data/app.db
        db_path = Path(__file__).resolve().parents[2] / "data" / "app.db"
    return f"sqlite+aiosqlite:///{db_path.as_posix()}"


class Settings:
    PROJECT_NAME: str = "AutoWeChat"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"

    DATABASE_URL: str = os.getenv("DATABASE_URL", _default_database_url())

    WECHAT_API_BASE_URL: str = os.getenv("WECHAT_API_BASE_URL", "http://127.0.0.1:5030")

    SECRET_KEY: str = os.getenv("SECRET_KEY", "your-secret-key-here-change-in-production")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    BACKEND_CORS_ORIGINS: List[str] = ["http://localhost:5173", "http://localhost:5175", "http://localhost:3000"]

    SYNC_INTERVAL_MINUTES: int = 5
    AUTO_SYNC_ENABLED: bool = False


@lru_cache()
def get_settings():
    return Settings()


settings = get_settings()
