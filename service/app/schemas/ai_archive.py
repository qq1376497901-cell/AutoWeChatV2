from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ArchiveRebuildRequest(BaseModel):
    talker_id: int
    chunk_size: int = Field(default=100, ge=20, le=300)
    max_chars: int = Field(default=4000, ge=1000, le=12000)
    force: bool = False


class ArchiveIncrementalRequest(BaseModel):
    talker_id: int
    chunk_size: int = Field(default=100, ge=20, le=300)
    max_chars: int = Field(default=4000, ge=1000, le=12000)


class ArchiveBuildResponse(BaseModel):
    talker_id: int
    processed_messages: int
    chunks_created: int
    memories_created: int
    keywords_upserted: int
    used_ai: bool


class ArchiveKeywordItem(BaseModel):
    keyword: str
    normalized_keyword: str
    weight: float
    last_seen_at: Optional[datetime] = None


class ArchiveKeywordListResponse(BaseModel):
    talker_id: int
    items: List[ArchiveKeywordItem]


class ArchiveMemoryResponse(BaseModel):
    talker_id: int
    period_type: str
    period_start: datetime
    period_end: datetime
    source_chunk_count: int
    memory: Dict[str, Any]


class ArchiveRetrieveRequest(BaseModel):
    talker_id: int
    query: str
    top_k: int = Field(default=3, ge=1, le=10)


class ArchiveRetrieveItem(BaseModel):
    chunk_id: int
    score: float
    start_time: datetime
    end_time: datetime
    summary: str
    keywords: List[str]


class ArchiveRetrieveResponse(BaseModel):
    talker_id: int
    query: str
    items: List[ArchiveRetrieveItem]
