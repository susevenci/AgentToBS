from app.core.events import sse
from app.core.tools.base import ToolRegistry, make_tool


def test_registry_schemas_and_dispatch():
    r = ToolRegistry()
    schema = make_tool(
        "echo",
        "回显",
        {"type": "object", "properties": {"x": {"type": "string"}}, "required": ["x"]},
    )
    r.register(schema, lambda a: a["x"])
    assert r.schemas()[0]["function"]["name"] == "echo"
    assert r.execute("echo", {"x": "hi"}) == "hi"
    assert "Error" in r.execute("missing", {})


def test_registry_catches_handler_errors():
    r = ToolRegistry()
    r.register(
        make_tool("boom", "抛错", {"type": "object", "properties": {}}),
        lambda a: (_ for _ in ()).throw(RuntimeError("bad")),
    )
    assert "Error" in r.execute("boom", {})


def test_sse_format():
    text = sse("token", {"delta": "你好"})
    assert text.startswith("event: token\ndata: ")
    assert text.endswith("\n\n")
