from fastapi import APIRouter
from .contacts import router as contacts_router
from .session import router as session_router
from .message import router as message_router
from .ai import router as ai_router
from .ai_archive import router as ai_archive_router
from .ai_config import router as ai_config_router

api_router = APIRouter()

api_router.include_router(contacts_router, prefix="/contacts")
api_router.include_router(session_router, prefix="/sessions")
api_router.include_router(message_router, prefix="/messages")
api_router.include_router(ai_router, prefix="/ai")
api_router.include_router(ai_archive_router, prefix="/ai")
api_router.include_router(ai_config_router, prefix="/ai")
