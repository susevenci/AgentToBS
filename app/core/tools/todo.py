VALID_STATUS = {"pending", "in_progress", "completed"}
STATUS_ICON = {"pending": "[ ]", "in_progress": "[~]", "completed": "[x]"}


def render_todos(items: list[dict]) -> str:
    if not items:
        return "(当前无待办事项)"
    lines = []
    for item in items:
        icon = STATUS_ICON.get(item.get("status", "pending"), "[?]")
        lines.append(f"  {icon} {item.get('id')}. {item.get('content', '')}")
    return "\n".join(lines)


class TodoStore:
    """按会话隔离的待办清单，状态为 pending / in_progress / completed。"""

    def __init__(self):
        self.items: list[dict] = []

    def _next_id(self) -> int:
        return max((item["id"] for item in self.items), default=0) + 1

    def add(self, content: str) -> str:
        content = (content or "").strip()
        if not content:
            return "Error: content 不能为空，请写明这一步要做什么。"
        self.items.append(
            {"id": self._next_id(), "content": content, "status": "pending"}
        )
        return "已添加：\n" + render_todos(self.items)

    def set_status(self, todo_id: int, status: str) -> str:
        if status not in VALID_STATUS:
            return f"Error: 非法状态 '{status}'，只允许 {sorted(VALID_STATUS)}。"
        target = next((item for item in self.items if item["id"] == todo_id), None)
        if target is None:
            return f"Error: 不存在编号为 {todo_id} 的任务。当前清单：\n{render_todos(self.items)}"
        if status == "in_progress":
            for item in self.items:
                if item is not target and item["status"] == "in_progress":
                    item["status"] = "pending"
        target["status"] = status
        return "已更新：\n" + render_todos(self.items)

    def list(self) -> str:
        pending = sum(1 for item in self.items if item["status"] == "pending")
        completed = sum(1 for item in self.items if item["status"] == "completed")
        summary = f"total={len(self.items)}, completed={completed}, pending={pending}"
        return f"{summary}\n当前清单：\n{render_todos(self.items)}"

    def has_unfinished(self) -> bool:
        return any(item["status"] != "completed" for item in self.items)

    def clear(self) -> None:
        self.items = []
