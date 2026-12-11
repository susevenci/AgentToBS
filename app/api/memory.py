from fastapi import APIRouter, Depends

from app.api.deps import Settings, get_settings
from app.core.memory import MemoryStore

router = APIRouter(prefix="/api/memory", tags=["memory"])


@router.get("")
async def read_memory(settings: Settings = Depends(get_settings)) -> dict:
    store = MemoryStore(
        settings.memory_dir, settings.templates_dir, settings.sessions_dir
    )
    return {
        "long_term": store.read_memory(),
        "user_profile": store.read_user(),
        "episodes": [
            episode["metadata"] for episode in store.read_episodes()
        ],
    }
