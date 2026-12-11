import json

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import Settings, get_settings
from app.config import MCPServerConfig
from app.core.tools.mcp_bridge import MCPBridge

router = APIRouter(prefix="/api/mcp", tags=["mcp"])

_status_cache: dict[str, dict] = {}


def _read_config(settings: Settings) -> list[MCPServerConfig]:
    path = settings.config_file
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []
    return [MCPServerConfig(**item) for item in data.get("servers", [])]


def _write_config(settings: Settings, servers: list[MCPServerConfig]) -> None:
    settings.config_file.parent.mkdir(parents=True, exist_ok=True)
    settings.config_file.write_text(
        json.dumps(
            {"servers": [server.model_dump() for server in servers]},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


@router.get("/servers")
async def list_servers(settings: Settings = Depends(get_settings)) -> list[dict]:
    result = []
    for server in _read_config(settings):
        cached = _status_cache.get(server.id, {})
        result.append(
            {
                **server.model_dump(),
                "status": cached.get("status", "disconnected"),
                "tools": cached.get("tools", []),
            }
        )
    return result


@router.put("/servers")
async def save_servers(
    body: dict, settings: Settings = Depends(get_settings)
) -> list[dict]:
    servers = [MCPServerConfig(**item) for item in body.get("servers", [])]
    _write_config(settings, servers)
    for server in servers:
        _status_cache.pop(server.id, None)
    return await list_servers(settings)


@router.post("/servers/{server_id}/test")
async def test_server(
    server_id: str, settings: Settings = Depends(get_settings)
) -> dict:
    server = next((s for s in _read_config(settings) if s.id == server_id), None)
    if server is None:
        raise HTTPException(status_code=404, detail=f"MCP 服务 '{server_id}' 不存在")
    bridge = MCPBridge(server.url, timeout=server.timeout_seconds)
    await bridge.connect()
    try:
        tools = [
            {"name": t.name, "description": t.description or ""}
            for t in bridge.tools
        ]
        result = {
            "ok": bridge.error is None,
            "tools": tools,
            "error": bridge.error,
        }
    finally:
        await bridge.close()
    _status_cache[server_id] = {
        "status": "connected" if result["ok"] else "error",
        "tools": tools,
    }
    return result
