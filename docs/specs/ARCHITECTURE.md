# AgentToBS 架构设计（ARCHITECTURE）

- 版本：v1.0 / 2026-12-11
- 对应规格：`docs/specs/SPEC.md`

## 1. 总体分层

```
浏览器 (React + Vite + TS)
  |  HTTPS/JSON + SSE
  v
FastAPI 层 (app/api)      鉴权占位/参数校验/SSE 事件封装
  |  调用（不依赖 Request 对象）
  v
核心层 (app/core)
  AgentLoop  ToolRegistry  SkillLoader  MemoryStore  MCPBridge  SubagentRunner
  |                               |
  v                               v
存储层 (data/)            外部依赖
  sessions/*.jsonl          OpenAI 兼容 LLM API
  memory/*.md|jsonl         MCP Server (streamable-http)
  templates/USER.md         本地工作区文件与 shell
  config.json
```

## 2. 后端模块职责

| 路径 | 职责 |
| --- | --- |
| `app/main.py` | 创建 FastAPI app、挂载 API 路由、静态托管前端 `web/dist`、CORS |
| `app/config.py` | `Settings`（pydantic-settings）：`workspace_root`、`skills_dirs`、`memory_dir`、`templates_dir`、`max_steps`、`compact_after`、`keep_recent`、`command_timeout`、`mcp_servers` |
| `app/api/llm.py` | `POST /api/llm/test`、`GET /api/llm/models` |
| `app/api/chat.py` | `POST /api/chat` SSE 流、`POST /api/chat/cancel` |
| `app/api/sessions.py` | 会话列表、详情、删除、上下文清空 |
| `app/api/skills.py` | 技能清单与正文 |
| `app/api/mcp.py` | MCP 服务配置、连接状态、工具清单 |
| `app/api/memory.py` | 长期记忆/用户档案/情景记忆读取 |
| `app/core/agent.py` | `AgentLoop.run()`：构造系统提示、调用模型、执行工具、回填、Todo 未完成催办、记忆压缩 |
| `app/core/tools/base.py` | `Tool` 抽象与 `ToolRegistry`：注册、schema 汇总、按名执行 |
| `app/core/tools/builtin.py` | 内置工具实现（文件、命令、网页、技能、待办、记忆） |
| `app/core/tools/sandbox.py` | 路径沙箱校验、危险命令拦截、输出解码与截断 |
| `app/core/tools/mcp_bridge.py` | MCP 连接、list_tools 转换、call_tool 结果提取 |
| `app/core/tools/todo.py` | `TodoStore`：按会话隔离的任务清单状态机 |
| `app/core/subagent.py` | `SubagentRunner`：独立上下文、工具白名单、轮次上限、并发派发 |
| `app/core/memory.py` | `MemoryStore`：流水账、长期记忆、用户档案、情景记忆、压缩 |
| `app/core/skills.py` | `SkillLoader`：扫描、frontmatter 解析、清单与正文 |
| `app/core/events.py` | SSE 事件数据类：`token/tool_call/tool_result/todo/subagent/error/done` |

## 3. 关键数据结构

```python
LLMConfig = {base_url: str, api_key: str, model: str, temperature?: float}

ChatRequest = {
    session_id: str,
    message: str,
    llm: LLMConfig,
    mcp_server_ids: list[str] = [],
    skill_dirs: list[str] = [],     # 覆盖 Settings 的默认目录
}

SessionRecord = {ts, role, content, tool_call_id?, tool_calls?, name?}

TodoItem = {id: int, content: str, status: "pending|in_progress|completed"}

SkillMeta = {name: str, description: str, tags: list[str], path: str, body: str}

MCPServerConfig = {id: str, url: str, enabled: bool, timeout_seconds: int}
```

## 4. AgentLoop 状态机

```
  ┌──────────────────────────────────────────────┐
  │ 1. 重建 system prompt（记忆 + 技能 + 待办）    │
  │ 2. POST chat/completions（tools = 内置+MCP）   │
  └───────────────┬──────────────────────────────┘
                  v
       ┌─── message.tool_calls 为空？ ───┐
       | yes                             | no
       v                                 v
  有未完成任务？                   按 id 回填 assistant(tool_calls)
  yes → 追加提醒 user，继续        逐个执行工具 → 按 id 回填 role=tool
  no  → 清空 TodoStore，done       dispatch_subagent 并发执行
                  |                                 |
                  └──────── 步数 < max_steps ────────┘
                                      |
                                   超限 → error 事件 + done
```

约束：assistant 的 `tool_calls` 与 tool 结果的 `tool_call_id` 必须严格配对；MCP/内置工具共用同一工具表；同一会话的 TodoStore 在请求间保持。

## 5. 沙箱与安全

- `resolve_workspace_path(root, user_path)`：`Path(user_path)` 不做绝对路径解析前先拒绝；解析后 `relative_to(root.resolve())` 成功才允许；符号链接解析后同样校验；拒绝 `..` 越界。
- `run_command`：固定 `cwd=workspace_root`，`subprocess.run(..., capture_output=True, timeout=...)`；拦截正则列表命中即拒绝；输出先按 `locale.getpreferredencoding(False)` 解码，失败用 UTF-8 `errors="replace"`；结果截断到配置上限。
- `web_fetch`：只允许 `http/https`，超时 10s，默认抽取纯文本（剥 script/style），截断。
- API Key：请求体传入，仅存在于内存；SSE 事件与日志不得输出 Key；前端 localStorage 存储。
- 工具执行异常统一转成 `Error: ...` 字符串回填，不抛到 SSE 之外。

## 6. 存储布局

```
data/
  sessions/<session_id>.jsonl     # 会话流水，一行一条 JSON
  memory/MEMORY.md                # 长期记忆
  memory/episodes.jsonl           # 情景记忆
  templates/USER.md               # 用户档案
  config.json                     # 用户配置的技能目录/MCP 服务
```

首次启动自动创建目录与空模板；所有写文件用 UTF-8 显式编码。

## 7. 前端结构

```
web/
  src/
    main.tsx, App.tsx
    api/client.ts        # fetch + SSE 解析
    pages/Settings.tsx   # base_url/Key、测试、模型选择
    pages/Chat.tsx       # 消息流、工具时间线、Todo 面板
    pages/Sessions.tsx   # 会话列表与回看
    components/...
    store.ts             # localStorage 配置 + 会话状态
    styles.css           # 设计变量与主题
```

## 8. 错误处理与降级

| 场景 | 行为 |
| --- | --- |
| LLM 连接失败 | `/api/llm/test` 返回结构化错误；`/api/chat` 发 `error` 事件后结束 |
| MCP 服务不可达 | 该服务工具不可用，其余工具正常；接口显示连接状态 |
| 技能文件解码失败 | 跳过该文件，技能清单附告警 |
| 工具执行超时/异常 | 作为 tool result 返回错误文本 |
| 记忆压缩模型调用失败 | 保留完整 history，不压缩，不中断对话 |
| 前端 SSE 中断 | 停止按钮发 `/api/chat/cancel`；前端保留已收到消息 |
