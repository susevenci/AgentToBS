import asyncio
import copy
from types import SimpleNamespace

from app.config import Settings
from app.core.agent import AgentLoop
from app.core.memory import MemoryStore
from app.core.tools.base import make_tool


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
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=FakeMessage(reply.get("content"), reply.get("tool_calls", []))
                )
            ]
        )


def make_llm(completions):
    return SimpleNamespace(chat=SimpleNamespace(completions=completions))


def tool_call(call_id, name, arguments):
    return SimpleNamespace(
        id=call_id,
        function=SimpleNamespace(name=name, arguments=arguments),
    )


def make_loop(tmp_path, completions, **settings_kwargs):
    settings = Settings(workspace_root=tmp_path, **settings_kwargs)
    settings.ensure_dirs()
    memory = MemoryStore(settings.memory_dir, settings.templates_dir, settings.sessions_dir)
    loop = AgentLoop(
        make_llm(completions),
        "model-x",
        tmp_path,
        settings=settings,
        memory=memory,
    )
    loop.tools.register(
        make_tool(
            "echo",
            "回显输入",
            {
                "type": "object",
                "properties": {"x": {"type": "string"}},
                "required": ["x"],
            },
        ),
        lambda args: args["x"],
    )
    return loop, completions, memory


def test_tool_call_roundtrip(tmp_path):
    tc = tool_call("c1", "echo", '{"x":"hi"}')
    completions = FakeCompletions([{"tool_calls": [tc]}, {"content": "最终回答"}])
    loop, completions, _ = make_loop(tmp_path, completions)
    out = asyncio.run(loop.run("问题"))
    assert out["final"] == "最终回答"
    assert out["steps"] == 2
    messages = completions.calls[1]["messages"]
    assert messages[-2]["tool_calls"][0]["id"] == "c1"
    assert messages[-1] == {
        "role": "tool",
        "tool_call_id": "c1",
        "content": "hi",
        "name": "echo",
    }


def test_todo_reminder_and_clear(tmp_path):
    add = tool_call("a1", "add_todo", '{"content":"第一步"}')
    done = tool_call("a2", "set_todo_status", '{"todo_id":1,"status":"completed"}')
    completions = FakeCompletions(
        [
            {"tool_calls": [add]},
            {"content": "还没做完"},
            {"tool_calls": [done]},
            {"content": "全部完成"},
        ]
    )
    loop, completions, _ = make_loop(tmp_path, completions)
    out = asyncio.run(loop.run("做一件事"))
    assert out["final"] == "全部完成"
    assert len(completions.calls) == 4
    reminder = completions.calls[2]["messages"][-1]
    assert reminder["role"] == "user" and "尚未全部完成" in reminder["content"]
    assert loop.todo.items == []


def test_compaction_creates_episode(tmp_path):
    completions = FakeCompletions(
        [
            {"content": "回答"},
            {"content": "早期对话摘要"},
            {"content": "# 长期记忆\n更新后的记忆\n"},
        ]
    )
    loop, _, memory = make_loop(
        tmp_path, completions, compact_after=3, keep_recent=1
    )
    loop.history.extend(
        [
            {"role": "user", "content": "老问题1"},
            {"role": "assistant", "content": "老回答1"},
        ]
    )
    asyncio.run(loop.run("新问题"))
    episodes = memory.read_episodes()
    assert episodes and episodes[0]["metadata"]["summary"] == "早期对话摘要"
    assert any("早期对话摘要" in str(m.get("content")) for m in loop.history)


def test_builtin_tools_receive_unwrapped_args(tmp_path):
    skill_dir = tmp_path / "skills" / "demo"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(
        "---\nname: demo-skill\ndescription: 测试技能\n---\n技能正文",
        encoding="utf-8",
    )
    (tmp_path / "skills").mkdir(parents=True, exist_ok=True)

    tc_write = tool_call("w1", "write_file", '{"path":"hello.txt","content":"内容A"}')
    tc_read = tool_call("r1", "read_file", '{"path":"hello.txt"}')
    tc_skill = tool_call("s1", "load_skill", '{"skill_name":"demo-skill"}')
    completions = FakeCompletions(
        [
            {"tool_calls": [tc_write, tc_skill]},
            {"tool_calls": [tc_read]},
            {"content": "完成"},
        ]
    )
    loop, _, memory = make_loop(tmp_path, completions, skills_dirs=["skills"])
    out = asyncio.run(loop.run("写文件并读回"))
    assert out["final"] == "完成"
    assert (tmp_path / "hello.txt").read_text(encoding="utf-8") == "内容A"

    results = {
        item["name"]: item["content"]
        for item in memory.read_session("default")
        if item.get("role") == "tool"
    }
    assert "内容A" in results["read_file"]
    assert "技能正文" in results["load_skill"]


def test_dispatch_subagent_visible_and_runs(tmp_path):
    names = [s["function"]["name"] for s in make_loop(tmp_path, FakeCompletions([]))[0].all_schemas()]
    assert "dispatch_subagent" in names

    (tmp_path / "hello.txt").write_text("子智能体读到了内容", encoding="utf-8")
    dispatch = tool_call(
        "d1", "dispatch_subagent",
        '{"task":"读取 hello.txt 并回禀内容","agent_type":"tanshi"}',
    )
    sub_read = tool_call("r1", "read_file", '{"path":"hello.txt"}')
    completions = FakeCompletions(
        [
            {"tool_calls": [dispatch]},
            {"tool_calls": [sub_read]},
            {"content": "读到了：子智能体读到了内容"},
            {"content": "转述子智能体结论：读到了内容"},
        ]
    )
    events = []
    loop, completions, _ = make_loop(tmp_path, completions)
    handler = lambda name, payload: events.append((name, payload))
    loop.on_event = handler
    loop.subagents.on_event = handler
    out = asyncio.run(loop.run("派子智能体读文件"))
    assert out["final"] == "转述子智能体结论：读到了内容"
    subagent_events = [p for n, p in events if n == "subagent"]
    assert any(p["type"] == "tanshi" and p["status"] == "running" for p in subagent_events)
    assert any(p["status"] == "done" and "读到了" in p["summary"] for p in subagent_events)
    tool_results = [
        p for n, p in events if n == "tool_result" and p["name"] == "dispatch_subagent"
    ]
    assert tool_results and "读到了" in tool_results[0]["content"]
    assert any("侦察兵" in str(c["messages"]) for c in completions.calls)


def test_max_steps_stops(tmp_path):
    tc = tool_call("c1", "echo", '{"x":"hi"}')
    completions = FakeCompletions([{"tool_calls": [tc]} for _ in range(5)])
    loop, _, _ = make_loop(tmp_path, completions, max_steps=2)
    out = asyncio.run(loop.run("循环"))
    assert out["completed"] is False
    assert out["steps"] == 2
