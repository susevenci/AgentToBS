from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import Settings, get_settings
from app.core.memory import MemoryStore

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


def _store(settings: Settings) -> MemoryStore:
    return MemoryStore(settings.memory_dir, settings.templates_dir, settings.sessions_dir)


@router.get("")
async def list_sessions(settings: Settings = Depends(get_settings)) -> list[dict]:
    return _store(settings).list_sessions()


@router.get("/{session_id}")
async def get_session(
    session_id: str, settings: Settings = Depends(get_settings)
) -> dict:
    return {
        "session_id": session_id,
        "records": _store(settings).read_session(session_id),
    }


@router.delete("/{session_id}")
async def delete_session(
    session_id: str, settings: Settings = Depends(get_settings)
) -> dict:
    _store(settings).delete_session(session_id)
    return {"deleted": True}


@router.post("/{session_id}/clear")
async def clear_session(
    session_id: str, settings: Settings = Depends(get_settings)
) -> dict:
    _store(settings).clear_session(session_id)
    return {"cleared": True}
