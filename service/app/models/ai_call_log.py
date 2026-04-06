from sqlalchemy import Boolean, Column, DateTime, Integer, JSON, String, Text
from sqlalchemy.sql import func

from app.core.database import Base


class AICallLog(Base):
    __tablename__ = "ai_call_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    trace_id = Column(String(64), nullable=False, index=True)
    scene = Column(String(50), nullable=False, index=True)

    config_id = Column(Integer, nullable=True, index=True)
    provider = Column(String(50), nullable=True, index=True)
    model = Column(String(120), nullable=True)

    url = Column(String(1000), nullable=False)
    method = Column(String(16), nullable=False)
    attempt_label = Column(String(32), nullable=False)
    attempt_index = Column(Integer, nullable=False, default=1)

    request_headers_json = Column(JSON, nullable=True)
    request_body_json = Column(JSON, nullable=True)
    response_status_code = Column(Integer, nullable=True)
    response_headers_json = Column(JSON, nullable=True)
    response_body_text = Column(Text, nullable=True)

    success = Column(Boolean, nullable=False, default=False, index=True)
    error_message = Column(Text, nullable=True)
    duration_ms = Column(Integer, nullable=True)

    created_at = Column(DateTime, server_default=func.now(), nullable=False, index=True)
