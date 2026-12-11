from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

app = FastAPI(title="AgentToBS", version="1.0.0")

WEB_DIST = Path(__file__).resolve().parent.parent / "web" / "dist"


@app.get("/api/health")
async def health() -> dict:
    return {"status": "ok", "version": "1.0.0"}


if WEB_DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=WEB_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa(full_path: str):
        index = WEB_DIST / "index.html"
        if index.exists():
            return FileResponse(index)
        return {"detail": "Not Found"}, 404
