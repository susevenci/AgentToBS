import asyncio
import copy
from types import SimpleNamespace

from app.core.subagent import (
    SUBAGENT_SPECS,
    SubagentRunner,
    resolve_subagent_type,
)


class FakeMessage:
    def __init__(self, content=None, tool_calls=None):
        self.content = content
        self.tool_calls = tool_calls or []


class FakeCompletions:
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    async def create(self, **kwargs):
        snapshot = dict(kwargs)
        snapshot["messages"] = copy.deepcopy(kwargs["messages"])
        self.calls.append(snapshot)
        reply = self.replies.pop(0)
        message = FakeMessage(reply.get("content"), reply.get("tool_calls", []))
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def make_llm(completions):
    return SimpleNamespace(chat=SimpleNamespace(completions=completions))


def test_specs_whitelist_and_resolve():
    assert "write_file" not in SUBAGENT_SPECS["tanshi"]["tools"]
    assert "write_file" in SUBAGENT_SPECS["yingzao"]["tools"]
    assert resolve_subagent_type("bogus") == "yingzao"
    assert resolve_subagent_type("tanshi") == "tanshi"


def test_runner_uses_independent_context_and_returns_summary():
    completions = FakeCompletions([{"content": "回禀完成"}])
    runner = SubagentRunner(make_llm(completions), "model-x", lambda n, a: "ok")
    out = asyncio.run(runner.run("查资料", "tanshi"))
    assert out == "回禀完成"
    messages = completions.calls[0]["messages"]
    assert messages[0]["role"] == "system"
    assert messages[1] == {"role": "user", "content": "查资料"}
    assert len(messages) == 2


def test_runner_tool_roundtrip_and_whitelist():
    tc = SimpleNamespace(
        id="c1",
        function=SimpleNamespace(name="write_file", arguments='{"path":"a.txt"}'),
    )
    completions = FakeCompletions(
        [{"tool_calls": [tc]}, {"content": "已写入"}]
    )
    executed = []
    runner = SubagentRunner(
        make_llm(completions),
        "model-x",
        lambda n, a: executed.append((n, a)) or "ok",
    )
    asyncio.run(runner.run("写文件", "tanshi"))
    messages = completions.calls[1]["messages"]
    assert messages[-2]["tool_calls"][0]["id"] == "c1"
    assert messages[-1]["role"] == "tool" and messages[-1]["tool_call_id"] == "c1"
    assert "Error" in messages[-1]["content"]
    assert executed == []
