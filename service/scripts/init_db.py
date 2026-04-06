import asyncio
import sys
from pathlib import Path

from sqlalchemy import text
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


async def ensure_new_tables_sql(conn) -> None:
    """
    显式创建新增表（防止历史环境未更新模型注册时缺表）。
    仅在 SQLite 下执行，其他数据库继续依赖 Base.metadata.create_all。
    """
    if conn.dialect.name != "sqlite":
        return

    await conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS ai_persona_profiles (
                id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
                persona_id INTEGER NOT NULL,
                contact_id INTEGER,
                profile_version INTEGER NOT NULL DEFAULT 1,
                summary_json JSON NOT NULL,
                source_message_count INTEGER NOT NULL DEFAULT 0,
                sample_pairs INTEGER NOT NULL DEFAULT 0,
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(persona_id) REFERENCES ai_personas (id),
                FOREIGN KEY(contact_id) REFERENCES wechat_users (id)
            )
            """
        )
    )
    await conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS ai_recommend_modes (
                id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
                contact_id INTEGER,
                mode VARCHAR(20) NOT NULL DEFAULT 'recommend',
                enabled BOOLEAN NOT NULL DEFAULT 1,
                confidence_threshold FLOAT NOT NULL DEFAULT 0.85,
                cooldown_seconds INTEGER NOT NULL DEFAULT 120,
                allow_auto_send BOOLEAN NOT NULL DEFAULT 0,
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(contact_id) REFERENCES wechat_users (id)
            )
            """
        )
    )
    await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_ai_persona_profiles_persona_id ON ai_persona_profiles (persona_id)"))
    await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_ai_persona_profiles_contact_id ON ai_persona_profiles (contact_id)"))
    await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_ai_recommend_modes_contact_id ON ai_recommend_modes (contact_id)"))


async def init_db() -> None:
    """初始化数据库表结构（仅创建不存在的表）。"""
    ensure_db_path()

    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            await ensure_new_tables_sql(conn)

        print("Database initialized successfully.")
    except SQLAlchemyError as exc:
        print(f"Database initialization failed: {exc}")
        print("Hint: 请先停止占用数据库的进程（如正在运行的 uvicorn），再重试。")
        raise SystemExit(1)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(init_db())
