from collections.abc import Callable


def make_tool(name: str, description: str, parameters: dict) -> dict:
    """构造 OpenAI function calling 格式的工具声明。"""
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": parameters,
        },
    }


class ToolRegistry:
    """name -> (schema, handler) 注册表，执行异常统一转成错误字符串。"""

    def __init__(self):
        self._tools: dict[str, tuple[dict, Callable]] = {}

    def register(self, schema: dict, handler: Callable) -> None:
        name = schema["function"]["name"]
        self._tools[name] = (schema, handler)

    def names(self) -> list[str]:
        return list(self._tools.keys())

    def schemas(self) -> list[dict]:
        return [schema for schema, _ in self._tools.values()]

    def execute(self, name: str, args: dict) -> str:
        entry = self._tools.get(name)
        if entry is None:
            return f"Error: Unknown tool '{name}'. Available: {', '.join(self.names()) or '(none)'}"
        _, handler = entry
        try:
            return handler(args)
        except Exception as exc:
            return f"Error: 工具 {name} 执行失败: {exc}"
