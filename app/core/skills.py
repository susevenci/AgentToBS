import re
from pathlib import Path

import yaml

FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---\n(.*)", re.DOTALL)


class SkillLoader:
    """扫描指定目录下的 SKILL.md，解析 YAML frontmatter 与正文。"""

    def __init__(self, skills_dirs: list[Path] | list[str], workspace_root: Path | None = None):
        self.workspace_root = Path(workspace_root) if workspace_root else Path.cwd()
        self.skills_dirs = [self._resolve(d) for d in skills_dirs]
        self.skills: dict[str, dict] = {}
        self.warnings: list[str] = []
        self._load_all()

    def _resolve(self, directory: Path | str) -> Path:
        path = Path(directory)
        return path if path.is_absolute() else self.workspace_root / path

    def _load_all(self) -> None:
        for directory in self.skills_dirs:
            if not directory.exists():
                continue
            for file in sorted(directory.rglob("SKILL.md")):
                try:
                    text = file.read_text(encoding="utf-8")
                    meta, body = self._parse_frontmatter(text)
                    name = str(meta.get("name") or file.parent.name)
                    self.skills[name] = {
                        "meta": meta,
                        "body": body,
                        "path": str(file),
                    }
                except Exception as exc:
                    self.warnings.append(f"跳过 {file}: {exc}")

    @staticmethod
    def _parse_frontmatter(text: str) -> tuple[dict, str]:
        match = FRONTMATTER_RE.match(text)
        if not match:
            return {}, text.strip()
        try:
            meta = yaml.safe_load(match.group(1)) or {}
        except yaml.YAMLError:
            meta = {}
        if not isinstance(meta, dict):
            meta = {}
        return meta, match.group(2).strip()

    def get_descriptions(self) -> str:
        if not self.skills:
            return "(no skills available)"
        lines = []
        for name, skill in self.skills.items():
            meta = skill["meta"]
            line = f"  - {name}: {meta.get('description', 'No description')}"
            tags = meta.get("tags", "")
            if tags:
                if isinstance(tags, list):
                    tags = ", ".join(str(t) for t in tags)
                line += f" [{tags}]"
            lines.append(line)
        return "\n".join(lines)

    def get_content(self, name: str) -> str:
        skill = self.skills.get(name)
        if not skill:
            available = ", ".join(self.skills.keys()) or "(none)"
            return f"Error: Unknown skill '{name}'. Available: {available}"
        return f'<skill name="{name}">\n{skill["body"]}\n</skill>'

    def list_skills(self) -> list[dict]:
        return [
            {
                "name": name,
                "description": skill["meta"].get("description", ""),
                "tags": skill["meta"].get("tags", []),
                "path": skill["path"],
            }
            for name, skill in self.skills.items()
        ]
