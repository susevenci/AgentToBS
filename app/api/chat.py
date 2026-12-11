from pydantic import BaseModel
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from openai import AsyncOpenAI

from app.api.deps import Settings, get_settings
from app.api.mcp import _read_config
from app.core.agent import AgentLoop
from app.core.events import sse
from app.core.memory import MemoryStore
from app.core.skills import SkillLoader
from app.core.tools.mcp_bridge import MCPBridge

router = APIRouter(prefix="/api", tags=["chat"])
_active_loops: dict[str, AgentLoop] = {}


class LLMConfig(BaseModel):
    base_url: str
    api_key: str = ""
    model: str
    temperature: float | None = None


class ChatRequest(BaseModel):
    session_id: str
    message: str
    llm: LLMConfig
    mcp_server_ids: list[str] = []
    skill_dirs: list[str] = []


class CancelRequest(BaseModel):
    session_id: str


async def build_agent(request: ChatRequest, settings: Settings) -> AgentLoop:
    settings.ensure_dirs()
    memory = MemoryStore(
        settings.memory_dir, settings.templates_dir, settings.sessions_dir
    )
    skill_loader = SkillLoader(
        request.skill_dirs or settings.skills_dirs,
        workspace_root=settings.workspace_root,
    )
    configured = {server.id: server for server in _read_config(settings)}
    bridges = [
        MCPBridge(configured[server_id].url, configured[server_id].timeout_seconds)
        for server_id in request.mcp_server_ids
        if server_id in configured
    ]
    llm = AsyncOpenAI(
        base_url=request.llm.base_url.rstrip("/"),
        api_key=request.llm.api_key.strip() or "EMPTY",
    )
    loop = AgentLoop(
        llm,
        request.llm.model,
        settings.workspace_root,
        settings=settings,
        memory=memory,
        skill_loader=skill_loader,
        bridges=bridges,
    )
    await loop.setup_mcp()
    _active_loops[request.session_id] = loop
    return loop


@router.post("/chat")
async def chat(
    request: ChatRequest, settings: Settings = Depends(get_settings)
) -> StreamingResponse:
    async def generate():
        loop = None
        try:
            loop = await build_agent(request, settings)
            async for frame in loop.stream(
                request.message,
                session_id=request.session_id,
                temperature=request.llm.temperature,
            ):
                yield frame
        except Exception as exc:
            yield sse("error", {"message": str(exc)})
            yield sse(
                "done",
                {
                    "session_id": request.session_id,
                    "steps": 0,
                    "completed": False,
                },
            )
        finally:
            if loop is not None:
                await loop.close()
                _active_loops.pop(request.session_id, None)

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/chat/cancel")
async def cancel(request: CancelRequest) -> dict:
    loop = _active_loops.get(request.session_id)
    if loop is None:
        return {"cancelled": False}
    loop.cancel()
    return {"cancelled": True}
