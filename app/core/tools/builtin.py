import subprocess
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

from app.core.tools.sandbox import (
    decode_output,
    is_dangerous_command,
    resolve_workspace_path,
    truncate,
)


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self._parts: list[str] = []
        self._skip = False

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip = True

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._skip = False
        if tag in ("p", "br", "div", "li", "tr", "h1", "h2", "h3", "h4"):
            self._parts.append("\n")

    def handle_data(self, data):
        if not self._skip:
            self._parts.append(data)

    def get_text(self) -> str:
        import re

        return re.sub(r"\n{3,}", "\n\n", "".join(self._parts)).strip()


class BuiltinTools:
    """工作区受限的内置工具集合，所有方法返回字符串结果。"""

    def __init__(
        self,
        workspace_root: Path | str,
        skill_loader=None,
        memory=None,
        todo_store=None,
        command_timeout: int = 30,
        result_max_chars: int = 20000,
        dangerous_patterns: list[str] | None = None,
    ):
        self.workspace_root = Path(workspace_root).resolve()
        self.skill_loader = skill_loader
        self.memory = memory
        self.todo_store = todo_store
        self.command_timeout = command_timeout
        self.result_max_chars = result_max_chars
        self.dangerous_patterns = dangerous_patterns

    def _resolve(self, path: str):
        return resolve_workspace_path(self.workspace_root, path)

    def read_file(self, path: str) -> str:
        resolved = self._resolve(path)
        if isinstance(resolved, str):
            return resolved
        try:
            return truncate(resolved.read_text(encoding="utf-8"), self.result_max_chars)
        except Exception as exc:
            return f"Error reading {path}: {exc}"

    def write_file(self, path: str, content: str) -> str:
        resolved = self._resolve(path)
        if isinstance(resolved, str):
            return resolved
        try:
            resolved.parent.mkdir(parents=True, exist_ok=True)
            resolved.write_text(content, encoding="utf-8")
            return f"写入成功: {path}"
        except Exception as exc:
            return f"Error writing {path}: {exc}"

    def glob(self, pattern: str) -> str:
        if ".." in Path(pattern).parts or Path(pattern).is_absolute():
            return "Error: glob 模式不允许越出工作区。"
        matches = sorted(
            p.relative_to(self.workspace_root).as_posix()
            for p in self.workspace_root.glob(pattern)
            if p.is_file()
        )
        return "\n".join(matches) if matches else "(无匹配)"

    def run_command(self, command: str) -> str:
        if is_dangerous_command(command, self.dangerous_patterns):
            return "Error: 命令命中高危规则，已拒绝执行。"
        try:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                cwd=self.workspace_root,
                timeout=self.command_timeout,
            )
        except subprocess.TimeoutExpired:
            return f"Error: 命令超时（{self.command_timeout}s）。"
        except Exception as exc:
            return f"Error: 命令执行失败: {exc}"
        output = decode_output(result.stdout) or decode_output(result.stderr)
        if not output and result.returncode != 0:
            output = f"命令退出码 {result.returncode}，无输出。"
        return truncate(output, self.result_max_chars)

    def web_fetch(
        self, url: str, extract_mode: str = "text", max_chars: int = 8000
    ) -> str:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            return "Error: 仅支持 http/https URL。"
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                raw = response.read().decode("utf-8", errors="replace")
        except Exception as exc:
            return f"Error fetching {url}: {exc}"
        if extract_mode == "text":
            parser = _TextExtractor()
            parser.feed(raw)
            text = parser.get_text()
        else:
            text = raw
        return truncate(text, max_chars)

    def load_skill(self, skill_name: str) -> str:
        if self.skill_loader is None:
            return "Error: 未配置技能加载器。"
        return self.skill_loader.get_content(skill_name)

    def save_memory(self, note: str) -> str:
        if self.memory is None:
            return "Error: 未配置记忆存储。"
        self.memory.append_memory(note)
        return "已记入长期记忆。"

    def save_user_preference(self, preference: str) -> str:
        if self.memory is None:
            return "Error: 未配置记忆存储。"
        self.memory.append_user(preference)
        return "已记入用户档案。"
