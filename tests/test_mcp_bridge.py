from app.core.tools.mcp_bridge import MCPBridge, extract_text, to_openai_tools


class FakeTool:
    name = "add"
    description = "加法"
    input_schema = {"type": "object", "properties": {"a": {"type": "integer"}}}


def test_to_openai_tools():
    out = to_openai_tools([FakeTool()])
    assert out[0]["type"] == "function"
    assert out[0]["function"]["name"] == "add"
    assert out[0]["function"]["parameters"]["properties"]["a"]["type"] == "integer"


def test_to_openai_tools_empty_schema_fallback():
    class Empty(FakeTool):
        input_schema = None

    out = to_openai_tools([Empty()])
    assert out[0]["function"]["parameters"] == {"type": "object", "properties": {}}


def test_extract_text():
    assert extract_text([type("B", (), {"text": "结果"})()]) == "结果"
    assert extract_text([]) == ""


import asyncio


def test_bridge_call_with_fake_session():
    class FakeResult:
        content = [type("B", (), {"text": "42"})()]

    class FakeSession:
        async def list_tools(self):
            return type("R", (), {"tools": [FakeTool()]})()

        async def call_tool(self, name, args):
            return FakeResult()

    bridge = MCPBridge("http://127.0.0.1:8765/mcp", session=FakeSession())
    asyncio.run(bridge.connect())
    assert bridge.openai_tools()[0]["function"]["name"] == "add"
    assert asyncio.run(bridge.call_tool("add", {"a": 1})) == "42"
