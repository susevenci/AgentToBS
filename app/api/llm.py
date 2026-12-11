from fastapi import APIRouter, Query
from openai import AsyncOpenAI

router = APIRouter(prefix="/api/llm", tags=["llm"])


def _models_payload(data) -> list[dict]:
    return [
        {"id": model.id, "owned_by": getattr(model, "owned_by", None)}
        for model in data
        if getattr(model, "id", None)
    ]


async def probe(base_url: str, api_key: str) -> dict:
    url = (base_url or "").strip().rstrip("/")
    if not url.startswith(("http://", "https://")):
        return {"ok": False, "models": [], "error": "base_url 必须以 http:// 或 https:// 开头"}
    client = AsyncOpenAI(base_url=url, api_key=(api_key or "").strip() or "EMPTY")
    try:
        models = await client.models.list()
        return {"ok": True, "models": _models_payload(models.data), "error": None}
    except Exception as exc:
        return {"ok": False, "models": [], "error": f"连接失败: {exc}"}


@router.post("/test")
async def test_connection(body: dict) -> dict:
    return await probe(body.get("base_url", ""), body.get("api_key", ""))


@router.get("/models")
async def list_models(
    base_url: str = Query(...), api_key: str = Query("")
) -> list[dict]:
    result = await probe(base_url, api_key)
    if not result["ok"]:
        from fastapi import HTTPException

        raise HTTPException(status_code=502, detail=result["error"])
    return result["models"]
