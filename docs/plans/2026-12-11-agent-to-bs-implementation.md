# AgentToBS Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 在空目录 `E:/ZJH/Projects/AgentToBS` 中从零实现 FastAPI + React 的 Agent BS 应用，完整交付 6 项基础能力与 LLM 配置扩展功能。

**Architecture:** 后端 `app/core` 放与 HTTP 无关的核心（AgentLoop、工具、技能、记忆、子智能体、MCP），`app/api` 只做校验与 SSE 封装；前端 `web/` 用 React+TS 调用 API。会话状态按 `session_id` 隔离，流水落 `data/sessions/*.jsonl`。

**Tech Stack:** Python 3.11+ / FastAPI / openai / mcp 2.x / pytest / pydantic-settings；React 18 / Vite / TypeScript。

---

### Task 1: 项目骨架与依赖

**Files:**
- Create: `pyproject.toml`, `.gitignore`
- Create: `app/__init__.py`, `app/main.py`, `app/api/__init__.py`, `app/core/__init__.py`, `app/core/tools/__init__.py`
- Create: `web/package.json`, `web/vite.config.ts`, `web/tsconfig.json`, `web/index.html`, `web/src/main.tsx`, `web/src/styles.css`

**Step 1:** 创建目录结构（`docs` 已存在）。
Run: `mkdir -p app/api app/core/tools web/src tests`

**Step 2:** 写 `pyproject.toml`，声明依赖 `fastapi>=0.115`, `uvicorn[standard]`, `openai>=1.40`, `mcp>=2.0`, `pydantic-settings`, `pyyaml`, `httpx`, `pytest`, `pytest-asyncio`；配置 pytest `asyncio_mode=auto`。

**Step 3:** 写 `web/package.json`（react/react-dom/vite/typescript/@vitejs/plugin-react）与 `vite.config.ts`（proxy `/api` → `http://127.0.0.1:8000`）。

**Step 4:** 写 `app/main.py` 最小版本：`FastAPI()` + `/api/health`；静态目录 `web/dist` 存在时挂载。

**Step 5:** 安装并验证。
Run: `npm install --prefix web && python -c "from app.main import app; print(app.title)"`
Expected: 输出标题且无导入错误。

**Step 6:** 初始化 git 并提交。
Run: `git init && git add . && git commit -m "chore: scaffold FastAPI + React project"`

---

### Task 2: 配置与存储初始化

**Files:**
- Create: `app/config.py`, `tests/test_config.py`

**Step 1: 写失败测试** `tests/test_config.py`
```python
from app.config import Settings

def test_settings_defaults(tmp_path):
    s = Settings(workspace_root=tmp_path)
    assert s.max_steps == 20
    assert s.compact_after == 20
    assert s.keep_recent == 10
    assert s.command_timeout == 30

def test_ensure_dirs_creates_memory_templates(tmp_path):
    s = Settings(workspace_root=tmp_path, memory_dir=tmp_path/"data/memory",
                 templates_dir=tmp_path/"data/templates")
    s.ensure_dirs()
    assert (tmp_path/"data/memory/MEMORY.md").exists()
    assert (tmp_path/"data/templates/USER.md").exists()
```

**Step 2:** Run `pytest tests/test_config.py -v` → FAIL（模块不存在）。

**Step 3:** 实现 `app/config.py`：`Settings(BaseSettings)` 含上述字段 + `skills_dirs: list[str] = ["skills"]`、`mcp_servers: list[MCPServerConfig] = []`、`tool_result_max_chars=20000`、`dangerous_command_patterns`；`ensure_dirs()` 创建目录与 UTF-8 空模板。

**Step 4:** Run `pytest tests/test_config.py -v` → PASS。

**Step 5:** Commit `git add app/config.py tests/test_config.py && git commit -m "feat: settings and data bootstrap"`

---

### Task 3: SkillLoader

**Files:**
- Create: `app/core/skills.py`, `tests/test_skills.py`

**Step 1: 失败测试**
```python
from app.core.skills import SkillLoader

def test_scan_frontmatter_and_fallback_name(tmp_path):
    d = tmp_path/"skills"; (d/"alpha").mkdir(parents=True)
    (d/"alpha/SKILL.md").write_text(
        "---\nname: alpha\ndescription: 示例技能\ntags: [demo, test]\n---\n正文内容",
        encoding="utf-8")
    (d/"beta").mkdir(); (d/"beta/SKILL.md").write_text("无 frontmatter 正文", encoding="utf-8")
    loader = SkillLoader([d])
    assert loader.get_descriptions().count("- alpha") == 1
    assert "示例技能" in loader.get_descriptions()
    assert "beta" in loader.skills
    assert "正文内容" in loader.get_content("alpha")

def test_unknown_skill_lists_available(tmp_path):
    loader = SkillLoader([tmp_path])
    assert "Available" in loader.get_content("missing")
```

**Step 2:** Run `pytest tests/test_skills.py -v` → FAIL。

**Step 3:** 实现 `SkillLoader`：`rglob("SKILL.md")`、`re.match(r"^---\n(.*?)\n---\n(.*)", text, re.DOTALL)`、`yaml.safe_load`；异常收集到 `warnings`；`get_descriptions()` 输出 `  - name: description [tags]`。

**Step 4:** Run `pytest tests/test_skills.py -v` → PASS。

**Step 5:** Commit。

---

### Task 4: MemoryStore 与会话流水

**Files:**
- Create: `app/core/memory.py`, `tests/test_memory.py`

**Step 1: 失败测试**
```python
from app.core.memory import MemoryStore, json_safe

def test_append_history_and_read(tmp_path):
    m = MemoryStore(tmp_path/"mem", tmp_path/"tpl")
    m.append_history("s1", {"role":"user","content":"你好"})
    m.append_history("s1", {"role":"assistant","content":"在的","tool_calls":[{"id":"1"}]})
    recs = m.read_session("s1")
    assert [r["role"] for r in recs] == ["user","assistant"]
    assert recs[1]["tool_calls"][0]["id"] == "1"

def test_append_memory_is_additive(tmp_path):
    m = MemoryStore(tmp_path/"mem", tmp_path/"tpl")
    m.append_memory("第一条"); m.append_memory("第二条")
    text = m.read_memory()
    assert "第一条" in text and "第二条" in text

def test_append_episode(tmp_path):
    m = MemoryStore(tmp_path/"mem", tmp_path/"tpl")
    m.append_episode("摘要", [{"role":"user","content":"老对话"}])
    ep = m.read_episodes()[0]
    assert ep["metadata"]["summary"] == "摘要"
    assert ep["content"][0]["content"] == "老对话"

def test_json_safe_handles_unknown():
    assert json_safe(object()) != ""
```

**Step 2:** Run → FAIL。

**Step 3:** 实现：`sessions/<id>.jsonl` 每行 `{ts,role,content,tool_call_id?,tool_calls?,name?}`；`append_memory`/`append_user` 追加带时间戳列表项；`write_memory` 覆写；`append_episode` 写 `episodes.jsonl`；`json_safe()` 递归处理 pydantic `model_dump`。

**Step 4:** Run → PASS。

**Step 5:** Commit。

---

### Task 5: TodoStore 状态机

**Files:**
- Create: `app/core/tools/todo.py`, `tests/test_todo.py`

**Step 1: 失败测试**
```python
from app.core.tools.todo import TodoStore, render_todos

def test_add_and_single_in_progress():
    s = TodoStore()
    s.add("第一步"); s.add("第二步")
    s.set_status(1, "in_progress"); s.set_status(2, "in_progress")
    assert s.items[0]["status"] == "pending"
    assert s.items[1]["status"] == "in_progress"
    assert "[~] 2." in render_todos(s.items)

def test_invalid_status_and_missing_id():
    s = TodoStore(); s.add("任务")
    assert "Error" in s.set_status(1, "done")
    assert "Error" in s.set_status(99, "completed")

def test_has_unfinished_and_clear():
    s = TodoStore(); s.add("任务")
    assert s.has_unfinished()
    s.set_status(1, "completed")
    assert not s.has_unfinished()
    s.clear(); assert s.items == []
```

**Step 2:** Run → FAIL。

**Step 3:** 实现 `TodoStore`（`add` 返回渲染文本、`set_status` 校验 + 单一 in_progress 互斥、`list` 返回 `total/completed/pending` + 渲染、`has_unfinished`、`clear`），`render_todos` 用 `[ ]/[~]/[x]`。

**Step 4:** Run → PASS。

**Step 5:** Commit。

---

### Task 6: 沙箱与内置工具

**Files:**
- Create: `app/core/tools/sandbox.py`, `app/core/tools/builtin.py`, `tests/test_tools.py`

**Step 1: 失败测试**
```python
from app.core.tools.sandbox import resolve_workspace_path, is_dangerous_command, decode_output
from app.core.tools.builtin import BuiltinTools

def test_path_sandbox(tmp_path):
    assert resolve_workspace_path(tmp_path, "a/b.txt") == tmp_path/"a/b.txt"
    assert "Error" in resolve_workspace_path(tmp_path, "../escape.txt")
    assert "Error" in resolve_workspace_path(tmp_path, str(tmp_path.parent/"x.txt"))

def test_dangerous_command():
    assert is_dangerous_command("rm -rf /")
    assert not is_dangerous_command("python --version")

def test_decode_output():
    assert decode_output("你好".encode("utf-8")).strip() == "你好"

def test_read_write_file_and_glob(tmp_path):
    t = BuiltinTools(tmp_path, skill_loader=None, memory=None, todo_store=None)
    assert "写入成功" in t.write_file("sub/a.txt", "内容")
    assert t.read_file("sub/a.txt") == "内容"
    assert "sub/a.txt" in t.glob("**/*.txt")
```

**Step 2:** Run → FAIL。

**Step 3:** 实现 `sandbox.py`：`resolve_workspace_path`（拒绝绝对/越界/符号链接逃逸，返回字符串错误）、`is_dangerous_command`（正则列表）、`decode_output`（系统编码优先 + UTF-8 容错）、`truncate`。实现 `BuiltinTools`：`write_file/read_file/glob/run_command/web_fetch/load_skill/save_memory/save_user_preference`，全部返回字符串。

**Step 4:** Run → PASS。

**Step 5:** Commit。

---

### Task 7: ToolRegistry 与事件

**Files:**
- Create: `app/core/tools/base.py`, `app/core/events.py`, `tests/test_registry.py`

**Step 1: 失败测试**
```python
from app.core.tools.base import ToolRegistry, make_tool

def test_registry_schemas_and_dispatch():
    r = ToolRegistry()
    r.register(make_tool("echo", "回显", {"type":"object","properties":{"x":{"type":"string"}},"required":["x"]}),
               lambda a: a["x"])
    assert r.schemas()[0]["function"]["name"] == "echo"
    assert r.execute("echo", {"x":"hi"}) == "hi"
    assert "Error" in r.execute("missing", {})
```

**Step 2:** Run → FAIL。

**Step 3:** 实现 `make_tool(name, description, parameters)` 返回 OpenAI function 结构；`ToolRegistry` 用 dict 保存 name→(schema, handler)，`schemas()` 返回列表，`execute()` 捕获异常转 `Error: ...`。`app/core/events.py` 定义 `sse(event, data)` 格式化函数。

**Step 4:** Run → PASS。

**Step 5:** Commit。

---

### Task 8: MCP 桥接

**Files:**
- Create: `app/core/tools/mcp_bridge.py`, `tests/test_mcp_bridge.py`

**Step 1: 失败测试**
```python
from app.core.tools.mcp_bridge import to_openai_tools, extract_text, MCPBridge

class FakeTool:
    name="add"; description="加法"; input_schema={"type":"object","properties":{}}

def test_to_openai_tools():
    out = to_openai_tools([FakeTool()])
    assert out[0]["type"] == "function"
    assert out[0]["function"]["parameters"] == {"type":"object","properties":{}}

def test_extract_text():
    assert extract_text([type("B",(),{"text":"结果"})()]) == "结果"
```

**Step 2:** Run → FAIL。

**Step 3:** 实现：`to_openai_tools`（字段映射 + 空 schema 兜底）、`extract_text`（取文本块，否则 JSON 序列化）、`MCPBridge.connect(url, timeout)` 用 `streamable_http_client` + `ClientSession.initialize()`，`list_tools()`，`call_tool(name,args)`；连接异常由调用方降级处理。

**Step 4:** Run → PASS。

**Step 5:** Commit。

---

### Task 9: 子智能体

**Files:**
- Create: `app/core/subagent.py`, `tests/test_subagent.py`

**Step 1: 失败测试**
```python
from app.core.subagent import SubagentRunner, SUBAGENT_SPECS, resolve_subagent_type

def test_specs_whitelist_and_resolve():
    assert "write_file" not in SUBAGENT_SPECS["tanshi"]["tools"]
    assert "write_file" in SUBAGENT_SPECS["yingzao"]["tools"]
    assert resolve_subagent_type("bogus") == "yingzao"

def test_runner_uses_independent_context_and_returns_summary():
    seen = {}
    async def fake_create(**kw):
        seen["messages"] = kw["messages"]
        class M:
            content = "回禀完成"
            tool_calls = None
        class C: choices=[type("Ch",(),{"message":M()})()]
        return C()
    llm = type("L",(),{"chat":type("Chat",(),{"completions":type("C",(),{"create":staticmethod(fake_create)})()})()})()
    runner = SubagentRunner(llm, "model-x", lambda n,a: "ok")
    out = runner.run("查资料", "tanshi")
    assert out == "回禀完成"
    assert seen["messages"][1]["content"] == "查资料"
    assert len(seen["messages"]) == 2
```

**Step 2:** Run → FAIL。

**Step 3:** 实现 `SUBAGENT_SPECS`（`tanshi`/`yingzao` 的 system_prompt、tools 白名单、max_turns）、`resolve_subagent_type`、`SubagentRunner.run(task, agent_type, purpose)`：独立 `messages=[system,user]`、循环调用 LLM、工具结果按 `tool_call_id` 回填、无 tool_calls 返回总结、超限返回超时文案。提供 `run_many` 用 `asyncio.gather` 并发。

**Step 4:** Run → PASS。

**Step 5:** Commit。

---

### Task 10: AgentLoop 主循环（含 FakeLLM 集成测试）

**Files:**
- Create: `app/core/agent.py`, `tests/test_agent.py`

**Step 1: 失败测试**（关键路径：工具调用回填 + 未完成任务催办）
```python
import pytest
from app.core.agent import AgentLoop

class FakeCompletions:
    def __init__(self, replies): self.replies=list(replies); self.calls=[]
    async def create(self, **kw):
        self.calls.append(kw)
        r = self.replies.pop(0)
        class M:
            content = r.get("content")
            tool_calls = r.get("tool_calls", [])
        return type("R",(),{"choices":[type("C",(),{"message":M()})()]})()

@pytest.mark.asyncio
async def test_tool_call_roundtrip(tmp_path):
    tc = type("TC",(),{"id":"c1","function":type("F",(),{"name":"echo","arguments":'{"x":"hi"}'})()})()
    comp = FakeCompletions([{"tool_calls":[tc]}, {"content":"最终回答"}])
    llm = type("L",(),{"chat":type("Chat",(),{"completions":comp})()})()
    loop = AgentLoop(llm, "m", tmp_path)
    loop.tools.register(make_tool("echo","回显",{"type":"object","properties":{"x":{"type":"string"}}}), lambda a:a["x"])
    out = await loop.run("问题")
    assert out["final"] == "最终回答"
    messages = comp.calls[1]["messages"]
    assert messages[-2]["tool_calls"][0]["id"] == "c1"
    assert messages[-1]["role"] == "tool" and messages[-1]["tool_call_id"] == "c1"
```

**Step 2:** Run → FAIL。

**Step 3:** 实现 `AgentLoop`：构造系统提示（记忆+技能+Todo）、`tools.schemas()` + MCP schemas、调用 `await llm.chat.completions.create`、`message` 转 dict 时保留 tool_calls、执行工具（dispatch_subagent 并发）、回填 tool 消息、Todo 未完成催办、`max_steps` 上限、记忆压缩触发、`on_event` 回调发 SSE 事件。

**Step 4:** Run → PASS。

**Step 5:** Commit。

---

### Task 11: 基础 API 路由

**Files:**
- Create: `app/api/llm.py`, `app/api/skills.py`, `app/api/mcp.py`, `app/api/memory.py`, `app/api/sessions.py`, `tests/test_api_basic.py`

**Step 1: 失败测试**（用 `fastapi.testclient.TestClient`）
```python
from fastapi.testclient import TestClient
from app.main import app
client = TestClient(app)

def test_health():
    assert client.get("/api/health").json()["status"] == "ok"

def test_sessions_empty(tmp_path, monkeypatch):
    # 注入临时 Settings 后 GET /api/sessions 返回 []
    ...
```

**Step 2:** Run → FAIL。

**Step 3:** 实现各路由（依赖注入 `Settings`）；`POST /api/llm/test` 用 `AsyncOpenAI(..., base_url, api_key).models.list()` 取模型并映射错误；`/api/skills` 返回清单与 warnings；`/api/mcp/servers` 读写 `data/config.json`；`/api/memory` 读三个记忆文件；会话 CRUD。

**Step 4:** Run → PASS。

**Step 5:** Commit。

---

### Task 12: 聊天 SSE 路由

**Files:**
- Create: `app/api/chat.py`, `tests/test_api_chat.py`
- Modify: `app/main.py`（挂载 chat 路由）

**Step 1: 失败测试**：用 TestClient 请求 `/api/chat`，monkeypatch `AgentLoop.run` 为发送 `token/done` 事件的假实现，断言响应文本含 `event: token` 与 `event: done`。

**Step 2:** Run → FAIL。

**Step 3:** 实现 `POST /api/chat`：校验请求 → 创建按会话的 `MemoryStore`/`TodoStore`/`SkillLoader`/MCPBridge → 构造 `AsyncOpenAI` → `StreamingResponse(agent.run_stream(), media_type="text/event-stream")`；`on_event` 把 core 事件格式化为 SSE；异常发 `error` 事件后 `done`。`POST /api/chat/cancel` 设置 `asyncio.Event`。

**Step 4:** Run → PASS。

**Step 5:** Commit。

---

### Task 13: 前端骨架与设计系统

**Files:**
- Create: `web/src/api/client.ts`, `web/src/store.ts`, `web/src/App.tsx`, `web/src/styles.css`（替换占位）, `web/src/components/*.tsx`

**Step 1:** 定义 TypeScript 类型（`LLMConfig`, `ChatEvent`, `SessionInfo`, `SkillInfo`, `MCPServer`），`api/client.ts` 封装 `fetch` 与 SSE `fetch` 流解析。

**Step 2:** `store.ts` 用 localStorage 保存配置（`agenttosbs:llm`），键名固定；不保存日志中的 Key。

**Step 3:** `styles.css` 建立设计系统：深色工业终端美学，CSS 变量（`--bg`, `--panel`, `--accent`, `--text`, `--muted`），等宽标题字体 + 系统正文字体，网格背景与细边框，克制动画。

**Step 4:** `App.tsx` 三页路由（不引入 react-router，用 state 切页）：设置 / 聊天 / 会话。

**Step 5:** Run `npm run build --prefix web` → PASS。

**Step 6:** Commit。

---

### Task 14: 前端三个页面

**Files:**
- Create/Modify: `web/src/pages/Settings.tsx`, `web/src/pages/Chat.tsx`, `web/src/pages/Sessions.tsx`

**Step 1:** Settings：输入 `base_url`/`api_key` → 测试连接 → 模型下拉选择 → 保存到 localStorage；错误文案不回显 Key。

**Step 2:** Chat：消息列表（user/assistant）、流式 token 追加、工具时间线（名称/参数/结果/耗时/来源）、Todo 面板（状态徽章）、停止按钮、发送按钮、会话 ID 显示与复制。

**Step 3:** Sessions：会话列表、点击查看流水、删除、清空上下文。

**Step 4:** Run `npm run build --prefix web` → PASS。

**Step 5:** Commit。

---

### Task 15: 端到端验证

**Step 1:** `python -m pytest -q` → 全绿。

**Step 2:** `npm run build --prefix web` → 成功产出 `web/dist`。

**Step 3:** 启动 `uvicorn app.main:app --port 8000`，`curl http://127.0.0.1:8000/api/health` 与 `/api/skills` 验证。

**Step 4:** 如本机有可用 LLM 端点，用真实 Key 测试 `/api/llm/test` 与一次简单聊天；否则记录「未做真实模型连通测试」并说明原因。

**Step 5:** Commit 收尾，汇总未通过/未验证项。

---

## 执行约束

- 严格 TDD：每个核心模块先写失败测试、看它失败、再实现、再跑绿。
- 每个 Task 结束提交一次 git commit。
- 不引入计划外依赖；前端不引入 UI 组件库。
- 若某步失败超过 3 次，停止并报告，不猜测修复。
