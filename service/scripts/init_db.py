import asyncio
import sys
from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError

# 允许从 service/scripts 目录直接运行脚本
ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.core.config import settings
from app.core.database import Base, engine
import app.models  # noqa: F401  # 确保模型注册到 Base.metadata


def ensure_db_path() -> None:
    """确保 SQLite 数据库目录存在。"""
    db_url = settings.DATABASE_URL
    if not db_url.startswith("sqlite"):
        return

    if "///" not in db_url:
        return

    raw_path = db_url.split("///", 1)[1]
    if not raw_path or raw_path == ":memory:":
        return

    db_path = Path(raw_path)
    if not db_path.is_absolute():
        db_path = ROOT_DIR / db_path

    db_path.parent.mkdir(parents=True, exist_ok=True)


async def init_db() -> None:
    """初始化数据库表结构（仅创建不存在的表）。"""
    ensure_db_path()

    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        print("Database initialized successfully.")
    except SQLAlchemyError as exc:
        print(f"Database initialization failed: {exc}")
        print("Hint: 请先停止占用数据库的进程（如正在运行的 uvicorn），再重试。")
        raise SystemExit(1)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(init_db())
