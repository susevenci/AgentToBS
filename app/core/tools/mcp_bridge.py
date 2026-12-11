import json
from contextlib import AsyncExitStack

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


def to_openai_tools(tools) -> list[dict]:
    """把 MCP 工具声明转换成 OpenAI function calling 格式。"""
    result = []
    for tool in tools:
        schema = getattr(tool, "input_schema", None) or {
            "type": "object",
            "properties": {},
        }
        result.append(
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description or "",
                    "parameters": schema,
                },
            }
        )
    return result


def extract_text(content) -> str:
    """从 MCP CallToolResult.content 中提取文本，无文本块则返回 JSON。"""
    texts = []
    for block in content or []:
        text = getattr(block, "text", None)
        if text is not None:
            texts.append(str(text))
    if texts:
        return "\n".join(texts)
    if not content:
        return ""
    try:
        return json.dumps(
            [b.model_dump() if hasattr(b, "model_dump") else str(b) for b in content],
            ensure_ascii=False,
        )
    except Exception as exc:
        return f"Error: 无法解析 MCP 工具结果: {exc}"


class MCPBridge:
    """一个 MCP Server 的客户端封装；连接失败时不抛异常，记录到 self.error。"""

    def __init__(self, url: str, timeout: int = 10, session=None):
        self.url = url
        self.timeout = timeout
        self._session = session
        self._stack: AsyncExitStack | None = None
        self.tools = []
        self.error: str | None = None

    async def connect(self) -> "MCPBridge":
        try:
            if self._session is None:
                stack = AsyncExitStack()
                read, write = await stack.enter_async_context(
                    streamable_http_client(self.url)
                )
                session = await stack.enter_async_context(ClientSession(read, write))
                await session.initialize()
                self._stack = stack
                self._session = session
            result = await self._session.list_tools()
            self.tools = list(result.tools)
        except Exception as exc:
            self.error = str(exc)
            if self._stack is not None:
                try:
                    await self._stack.aclose()
                except Exception:
                    pass
                self._stack = None
        return self

    async def close(self) -> None:
        if self._stack is not None:
            try:
                await self._stack.aclose()
            except Exception:
                pass
            self._stack = None

    def openai_tools(self) -> list[dict]:
        return to_openai_tools(self.tools)

    async def call_tool(self, name: str, args: dict) -> str:
        if self._session is None:
            return f"Error: MCP 服务不可用: {self.error or self.url}"
        try:
            result = await self._session.call_tool(name, args)
            return extract_text(getattr(result, "content", []))
        except Exception as exc:
            return f"Error: MCP 工具 {name} 调用失败: {exc}"
