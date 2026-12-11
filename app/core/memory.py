import json
from datetime import datetime
from pathlib import Path

from app.config import MEMORY_TEMPLATE, USER_TEMPLATE


def json_safe(value):
    """把任意值转成能写进 jsonl 的形式。"""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, list):
        return [json_safe(v) for v in value]
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if hasattr(value, "model_dump"):
        return json_safe(value.model_dump())
    return str(value)


class MemoryStore:
    """会话流水、长期记忆、用户档案与情景记忆的统一入口。"""

    def __init__(
        self,
        memory_dir: Path,
        templates_dir: Path,
        sessions_dir: Path | None = None,
    ):
        self.memory_dir = Path(memory_dir)
        self.templates_dir = Path(templates_dir)
        self.sessions_dir = Path(sessions_dir) if sessions_dir else self.memory_dir.parent / "sessions"
        self.memory_file = self.memory_dir / "MEMORY.md"
        self.user_file = self.templates_dir / "USER.md"
        self.history_file = self.memory_dir / "history.jsonl"
        self.episode_file = self.memory_dir / "episodes.jsonl"
        self.ensure_files()

    def ensure_files(self) -> None:
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        self.templates_dir.mkdir(parents=True, exist_ok=True)
        self.sessions_dir.mkdir(parents=True, exist_ok=True)
        if not self.memory_file.exists():
            self.memory_file.write_text(MEMORY_TEMPLATE, encoding="utf-8")
        if not self.user_file.exists():
            self.user_file.write_text(USER_TEMPLATE, encoding="utf-8")
        for path in (self.history_file, self.episode_file):
            if not path.exists():
                path.touch()

    def _session_file(self, session_id: str) -> Path:
        safe_id = "".join(c for c in session_id if c.isalnum() or c in "-_")
        if not safe_id:
            safe_id = "default"
        return self.sessions_dir / f"{safe_id}.jsonl"

    # ---------- 会话流水 ----------
    def append_history(self, session_id: str, message: dict) -> None:
        record = {
            "ts": datetime.now().isoformat(timespec="seconds"),
            "role": message.get("role"),
            "content": json_safe(message.get("content")),
        }
        for key in ("tool_call_id", "tool_calls", "name"):
            if message.get(key) is not None:
                record[key] = json_safe(message[key])
        with self._session_file(session_id).open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    def read_session(self, session_id: str) -> list[dict]:
        path = self._session_file(session_id)
        if not path.exists():
            return []
        records = []
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return records

    def list_sessions(self) -> list[dict]:
        sessions = []
        for path in self.sessions_dir.glob("*.jsonl"):
            records = self.read_session(path.stem)
            if not records:
                continue
            text = next(
                (r.get("content") for r in records if r.get("role") == "user" and r.get("content")),
                "",
            )
            sessions.append(
                {
                    "session_id": path.stem,
                    "created_at": records[0].get("ts", ""),
                    "updated_at": records[-1].get("ts", ""),
                    "message_count": len(records),
                    "preview": str(text)[:80],
                }
            )
        return sorted(sessions, key=lambda s: s["updated_at"], reverse=True)

    def delete_session(self, session_id: str) -> None:
        self._session_file(session_id).unlink(missing_ok=True)

    def clear_session(self, session_id: str) -> None:
        self.delete_session(session_id)

    # ---------- 长期记忆与用户档案 ----------
    def append_memory(self, note: str) -> None:
        self.ensure_files()
        line = f"\n- [{datetime.now():%Y-%m-%d %H:%M}] {note.strip()}\n"
        with self.memory_file.open("a", encoding="utf-8") as f:
            f.write(line)

    def read_memory(self) -> str:
        self.ensure_files()
        return self.memory_file.read_text(encoding="utf-8")

    def write_memory(self, content: str) -> None:
        self.ensure_files()
        self.memory_file.write_text(content.strip() + "\n", encoding="utf-8")

    def append_user(self, preference: str) -> None:
        self.ensure_files()
        line = f"\n- [{datetime.now():%Y-%m-%d %H:%M}] {preference.strip()}\n"
        with self.user_file.open("a", encoding="utf-8") as f:
            f.write(line)

    def read_user(self) -> str:
        self.ensure_files()
        return self.user_file.read_text(encoding="utf-8")

    # ---------- 情景记忆 ----------
    def append_episode(self, summary: str, full_messages: list[dict]) -> None:
        self.ensure_files()
        record = {
            "metadata": {
                "ts": datetime.now().isoformat(timespec="seconds"),
                "message_count": len(full_messages),
                "summary": summary,
            },
            "content": [json_safe(m) for m in full_messages],
        }
        with self.episode_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    def read_episodes(self) -> list[dict]:
        self.ensure_files()
        episodes = []
        for line in self.episode_file.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                episodes.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return episodes
