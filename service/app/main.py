from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.api.v1 import api_router
from app.models import (
    WechatUser,
    ChatroomMember,
    Tag,
    UserTagLink,
    Message,
    AIRecommendation,
    AIChatStat,
    AIRecommendationUsage,
    FollowupLog,
    AIConfig,
    AIPersona,
    SyncRecord,
    SystemConfig,
    ChatArchiveChunk,
    ChatArchiveMemory,
    ChatArchiveKeyword,
    AICallLog,
)


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    openapi_url=f"{settings.API_V1_STR}/openapi.json"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[str(origin) for origin in settings.BACKEND_CORS_ORIGINS],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/")
async def root():
    return {
        "name": settings.PROJECT_NAME,
        "version": settings.VERSION
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy"}
