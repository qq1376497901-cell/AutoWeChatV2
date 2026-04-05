from typing import List
from functools import lru_cache
import os


class Settings:
    PROJECT_NAME: str = "AutoWeChat"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"

    DATABASE_URL: str = "sqlite+aiosqlite:///./data/app.db"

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
