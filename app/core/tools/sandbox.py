import locale
import re
from pathlib import Path

from app.config import DEFAULT_DANGEROUS_PATTERNS


def resolve_workspace_path(root: Path, user_path: str) -> Path | str:
    """把用户给的路径解析到工作区内；越界返回错误字符串。"""
    root_resolved = Path(root).resolve()
    candidate = Path(user_path)
    if candidate.is_absolute():
        return "Error: 不允许使用绝对路径，请提供工作区内的相对路径。"
    if ".." in candidate.parts:
        return "Error: 路径不允许越出工作区。"
    resolved = (root_resolved / candidate).resolve()
    try:
        resolved.relative_to(root_resolved)
    except ValueError:
        return "Error: 路径越出工作区（符号链接或路径解析结果不在允许范围内）。"
    return resolved


def is_dangerous_command(command: str, patterns: list[str] | None = None) -> bool:
    patterns = patterns if patterns is not None else DEFAULT_DANGEROUS_PATTERNS
    return any(re.search(pattern, command or "") for pattern in patterns)


def decode_output(data: bytes) -> str:
    """先按 UTF-8 严格解码，失败再按系统编码（Windows 中文为 GBK）解码。"""
    if not data:
        return ""
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        try:
            return data.decode(locale.getpreferredencoding(False))
        except (UnicodeDecodeError, LookupError):
            return data.decode("utf-8", errors="replace")


def truncate(text: str, max_chars: int) -> str:
    if max_chars <= 0 or len(text) <= max_chars:
        return text
    return text[:max_chars] + f"\n... (已截断，共 {len(text)} 字符)"
