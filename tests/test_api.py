from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_settings
from app.config import Settings
from app.main import app


@pytest.fixture
def env(tmp_path):
    settings = Settings(workspace_root=tmp_path)
    settings.ensure_dirs()
    app.dependency_overrides[get_settings] = lambda: settings
    client = TestClient(app)
    yield client, settings, tmp_path
    app.dependency_overrides.clear()


def test_health_and_empty_sessions(env):
    client, _, _ = env
    assert client.get("/api/health").json()["status"] == "ok"
    assert client.get("/api/sessions").json() == []


def test_skill_listing(env):
    client, _, tmp_path = env
    d = tmp_path / "skills" / "demo"
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(
        "---\nname: demo\ndescription: 演示技能\n---\n正文", encoding="utf-8"
    )
    data = client.get("/api/skills").json()
    assert any(s["name"] == "demo" for s in data["skills"])
    assert "正文" in client.get("/api/skills/demo").json()["body"]


def test_memory_endpoints(env):
    client, _, _ = env
    data = client.get("/api/memory").json()
    assert "长期记忆" in data["long_term"]
    assert data["episodes"] == []


def test_mcp_config_roundtrip(env):
    client, _, _ = env
    assert client.get("/api/mcp/servers").json() == []
    servers = [{"id": "local", "url": "http://127.0.0.1:8765/mcp", "enabled": True}]
    saved = client.put("/api/mcp/servers", json={"servers": servers}).json()
    assert saved[0]["id"] == "local"
    assert saved[0]["status"] == "disconnected"
    assert client.get("/api/mcp/servers").json()[0]["url"] == servers[0]["url"]


def test_llm_test_success_and_bad_url(env, monkeypatch):
    import app.api.llm as llm_module

    class FakeModels:
        async def list(self):
            return SimpleNamespace(
                data=[SimpleNamespace(id="m1", owned_by="local")]
            )

    class FakeClient:
        def __init__(self, **kwargs):
            assert kwargs["base_url"].endswith("/v1")

        models = FakeModels()

    monkeypatch.setattr(llm_module, "AsyncOpenAI", FakeClient)
    client, _, _ = env
    ok = client.post(
        "/api/llm/test", json={"base_url": "http://x/v1/", "api_key": "sk-test"}
    ).json()
    assert ok["ok"] is True and ok["models"][0]["id"] == "m1"
    bad = client.post("/api/llm/test", json={"base_url": "ftp://x", "api_key": ""}).json()
    assert bad["ok"] is False and "http" in bad["error"]


def test_chat_sse_stream(monkeypatch):
    from app.api import chat as chat_module
    from app.core.events import sse

    class FakeLoop:
        def __init__(self):
            self.closed = False

        async def stream(self, *args, **kwargs):
            yield sse("token", {"delta": "你好"})
            yield sse("done", {"session_id": "s1", "steps": 1, "completed": True})

        async def close(self):
            self.closed = True

    created = []

    async def fake_build(req, settings):
        loop = FakeLoop()
        created.append(loop)
        return loop

    monkeypatch.setattr(chat_module, "build_agent", fake_build)
    client = TestClient(app)
    response = client.post(
        "/api/chat",
        json={
            "session_id": "s1",
            "message": "你好",
            "llm": {"base_url": "http://x/v1", "api_key": "", "model": "m"},
        },
    )
    assert response.status_code == 200
    assert "event: token" in response.text
    assert "event: done" in response.text
    assert created and created[0].closed


def test_chat_full_pipeline_sse(monkeypatch, tmp_path):
    from app.api import chat as chat_module

    settings = Settings(workspace_root=tmp_path)
    settings.ensure_dirs()
    app.dependency_overrides[get_settings] = lambda: settings

    calls = []

    class FakeCompletions:
        async def create(self, **kwargs):
            calls.append(kwargs)
            if len(calls) == 1:
                tc = SimpleNamespace(
                    id="x1",
                    function=SimpleNamespace(name="add_todo", arguments='{"content":"步骤一"}'),
                )
                message = SimpleNamespace(content=None, tool_calls=[tc])
            elif len(calls) == 2:
                tc = SimpleNamespace(
                    id="x2",
                    function=SimpleNamespace(
                        name="set_todo_status",
                        arguments='{"todo_id":1,"status":"completed"}',
                    ),
                )
                message = SimpleNamespace(content=None, tool_calls=[tc])
            else:
                message = SimpleNamespace(content="任务完成", tool_calls=[])
            return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    fake_llm = SimpleNamespace(
        chat=SimpleNamespace(completions=FakeCompletions())
    )
    monkeypatch.setattr(chat_module, "AsyncOpenAI", lambda **kwargs: fake_llm)

    client = TestClient(app)
    try:
        response = client.post(
            "/api/chat",
            json={
                "session_id": "pipeline",
                "message": "执行任务",
                "llm": {
                    "base_url": "http://mock/v1",
                    "api_key": "",
                    "model": "mock-model",
                },
            },
        )
    finally:
        app.dependency_overrides.clear()

    text = response.text
    assert response.status_code == 200
    assert "event: tool_call" in text
    assert "event: todo" in text
    assert "event: token" in text
    assert "event: done" in text
    assert "任务完成" in text
