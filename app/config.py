from pathlib import Path

from pydantic import BaseModel, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

MEMORY_TEMPLATE = "# 长期记忆\n（重要事实、进行中的事项会记录在这里）\n\n"
USER_TEMPLATE = "# 用户档案\n（用户的偏好和习惯会记录在这里）\n\n"

DEFAULT_DANGEROUS_PATTERNS = [
    r"(?i)\brm\s+-rf\s+/(?![\w/])",
    r"(?i)\bformat\s+[a-zA-Z]:",
    r"(?i)\bmkfs\b",
    r"(?i)\bdel\s+/f\s+/s\s+/q\b",
    r"(?i)\bshutdown\s+(-s|-r|-t)\b",
    r"(?i)\bremove-item\b.*-recurse\b.*-force\b",
]


class MCPServerConfig(BaseModel):
    id: str
    url: str
    enabled: bool = True
    timeout_seconds: int = 10


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AGENTTOBS_", extra="ignore")

    workspace_root: Path = Path(".")
    memory_dir: Path = Path("data/memory")
    templates_dir: Path = Path("data/templates")
    sessions_dir: Path = Path("data/sessions")
    config_file: Path = Path("data/config.json")
    skills_dirs: list[str] = ["skills"]

    max_steps: int = 20
    compact_after: int = 20
    keep_recent: int = 10
    command_timeout: int = 30
    tool_result_max_chars: int = 20000

    mcp_servers: list[MCPServerConfig] = []
    dangerous_command_patterns: list[str] = DEFAULT_DANGEROUS_PATTERNS

    @model_validator(mode="after")
    def _resolve_paths(self) -> "Settings":
        self.workspace_root = self.workspace_root.resolve()
        for field in ("memory_dir", "templates_dir", "sessions_dir", "config_file"):
            value = getattr(self, field)
            if not value.is_absolute():
                setattr(self, field, self.workspace_root / value)
        return self

    def ensure_dirs(self) -> None:
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        self.templates_dir.mkdir(parents=True, exist_ok=True)
        self.sessions_dir.mkdir(parents=True, exist_ok=True)
        self.config_file.parent.mkdir(parents=True, exist_ok=True)

        memory_file = self.memory_dir / "MEMORY.md"
        if not memory_file.exists():
            memory_file.write_text(MEMORY_TEMPLATE, encoding="utf-8")

        user_file = self.templates_dir / "USER.md"
        if not user_file.exists():
            user_file.write_text(USER_TEMPLATE, encoding="utf-8")

        episode_file = self.memory_dir / "episodes.jsonl"
        if not episode_file.exists():
            episode_file.touch()


def get_settings() -> Settings:
    return Settings()
