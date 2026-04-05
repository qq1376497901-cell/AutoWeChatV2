from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.ai_archive import (
    ArchiveBuildResponse,
    ArchiveIncrementalRequest,
    ArchiveKeywordItem,
    ArchiveKeywordListResponse,
    ArchiveMemoryResponse,
    ArchiveRebuildRequest,
    ArchiveRetrieveRequest,
    ArchiveRetrieveResponse,
)
from app.services.chat_archive_service import ChatArchiveService

router = APIRouter(tags=["AI Archive"])


@router.post("/archive/rebuild", response_model=ArchiveBuildResponse)
async def rebuild_archive(
    request: ArchiveRebuildRequest,
    db: AsyncSession = Depends(get_db),
):
    service = ChatArchiveService(db)
    try:
        result = await service.rebuild_archive(
            talker_id=request.talker_id,
            chunk_size=request.chunk_size,
            max_chars=request.max_chars,
            force=request.force,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return ArchiveBuildResponse(**result.__dict__)


@router.post("/archive/incremental", response_model=ArchiveBuildResponse)
async def incremental_archive(
    request: ArchiveIncrementalRequest,
    db: AsyncSession = Depends(get_db),
):
    service = ChatArchiveService(db)
    try:
        result = await service.incremental_archive(
            talker_id=request.talker_id,
            chunk_size=request.chunk_size,
            max_chars=request.max_chars,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return ArchiveBuildResponse(**result.__dict__)


@router.get("/archive/{talker_id}/memory", response_model=ArchiveMemoryResponse)
async def get_archive_memory(
    talker_id: int,
    db: AsyncSession = Depends(get_db),
):
    service = ChatArchiveService(db)
    memory = await service.get_latest_memory(talker_id)
    if not memory:
        raise HTTPException(status_code=404, detail="archive memory not found, rebuild first")

    chunk_ids = memory.chunk_ids if isinstance(memory.chunk_ids, list) else []
    return ArchiveMemoryResponse(
        talker_id=talker_id,
        period_type=memory.period_type,
        period_start=memory.period_start,
        period_end=memory.period_end,
        source_chunk_count=len(chunk_ids),
        memory=memory.memory_json if isinstance(memory.memory_json, dict) else {},
    )


@router.get("/archive/{talker_id}/keywords", response_model=ArchiveKeywordListResponse)
async def get_archive_keywords(
    talker_id: int,
    limit: int = Query(default=30, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    service = ChatArchiveService(db)
    rows = await service.get_keywords(talker_id=talker_id, limit=limit)
    return ArchiveKeywordListResponse(
        talker_id=talker_id,
        items=[
            ArchiveKeywordItem(
                keyword=row.keyword,
                normalized_keyword=row.normalized_keyword,
                weight=float(row.weight or 0),
                last_seen_at=row.last_seen_at,
            )
            for row in rows
        ],
    )


@router.post("/archive/retrieve-context", response_model=ArchiveRetrieveResponse)
async def retrieve_archive_context(
    request: ArchiveRetrieveRequest,
    db: AsyncSession = Depends(get_db),
):
    service = ChatArchiveService(db)
    items = await service.retrieve_context(
        talker_id=request.talker_id,
        query=request.query,
        top_k=request.top_k,
    )
    return ArchiveRetrieveResponse(
        talker_id=request.talker_id,
        query=request.query,
        items=items,
    )
