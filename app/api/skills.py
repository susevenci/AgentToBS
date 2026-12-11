from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.deps import Settings, get_settings
from app.core.skills import SkillLoader

router = APIRouter(prefix="/api/skills", tags=["skills"])


def _loader(settings: Settings, dirs: str | None) -> SkillLoader:
    selected = [d for d in dirs.split(",") if d.strip()] if dirs else settings.skills_dirs
    return SkillLoader(selected, workspace_root=settings.workspace_root)


@router.get("")
async def list_skills(
    dirs: str | None = Query(None), settings: Settings = Depends(get_settings)
) -> dict:
    loader = _loader(settings, dirs)
    return {"skills": loader.list_skills(), "warnings": loader.warnings}


@router.get("/{name}")
async def get_skill(
    name: str, dirs: str | None = Query(None), settings: Settings = Depends(get_settings)
) -> dict:
    loader = _loader(settings, dirs)
    if name not in loader.skills:
        raise HTTPException(status_code=404, detail=f"技能 '{name}' 不存在")
    return {"name": name, "body": loader.skills[name]["body"]}
