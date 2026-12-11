# AgentToBS API 规格（API）

- 版本：v1.0 / 2026-12-11
- 基础路径：无前缀（后端根路径），前端开发时经 Vite proxy 代理 `/api` 到 `http://127.0.0.1:8000`
- 数据格式：JSON（`application/json`）；聊天为 `text/event-stream`

## 1. 通用约定

- 所有写操作成功返回 200/201，失败返回 4xx/5xx，body 为 `{"detail": "..."}`。
- 请求体字段名使用 snake_case。
- `api_key` 仅用于当次请求，服务端不持久化、不写入日志；错误响应中不得回显 `api_key` 原文。
- `session_id` 由前端生成 UUID，服务端首次收到时创建流水文件。

## 2. LLM 配置

### POST `/api/llm/test`

测试 OpenAI 兼容端点连通性并返回模型列表。

请求：
```json
{ "base_url": "http://10.10.246.181:10000/v1", "api_key": "sk-..." }
```

响应：
```json
{
  "ok": true,
  "models": [{ "id": "qwen38-27b-fp8", "owned_by": "local" }],
  "error": null
}
```

失败时 `ok=false`、`models=[]`、`error` 为面向用户的中文错误描述（超时 / 401 认证失败 / 连接失败 / base_url 格式错误）。空 `api_key` 允许（本地模型），服务端用占位值构造客户端。

### GET `/api/llm/models`

查询参数：`base_url`、`api_key`。响应同 `/api/llm/test` 的 `models` 数组；失败返回 502。

## 3. 聊天（SSE）

### POST `/api/chat`

请求：
```json
{
  "session_id": "uuid",
  "message": "帮我查一下今天的日期并写入 file.txt",
  "llm": { "base_url": "...", "api_key": "...", "model": "...", "temperature": 0.7 },
  "mcp_server_ids": ["local-time"],
  "skill_dirs": ["skills"]
}
```

响应：`Content-Type: text/event-stream`，事件格式 `event: <type>\ndata: <json>\n\n`。

| 事件 | data 结构 | 含义 |
| --- | --- | --- |
| `token` | `{"delta": "文本片段"}` | 模型流式文本增量（若上游不支持流则在最终一次性发出） |
| `tool_call` | `{"id","name","args","source":"builtin\|mcp","agent":"main\|sub","subagent_id"?}` | 模型请求调用工具 |
| `tool_result` | `{"id","name","content","elapsed_ms"}` | 工具执行结果（内容已截断） |
| `todo` | `{"todos":[{"id","content","status"}]}` | 待办清单变化 |
| `subagent` | `{"id","type","status":"running\|done\|timeout","summary"?}` | 子智能体状态 |
| `error` | `{"message": "..."}` | 不可恢复错误（不含 Key） |
| `done` | `{"session_id","steps","completed":true\|false}` | 本回合结束 |

服务端在流内完成：系统提示重建 → 模型调用 → 工具执行 → 结果回填 → Todo 催办 → 记忆压缩 → 流水落盘。

### POST `/api/chat/cancel`

请求 `{"session_id": "uuid"}`；标记取消标志，AgentLoop 在下一轮工具边界检查后停止并返回 `done`。

## 4. 会话

### GET `/api/sessions`

响应：`[{"session_id","created_at","updated_at","message_count","preview"}]`，按 `updated_at` 倒序。

### GET `/api/sessions/{session_id}`

响应：`{"session_id","records":[{"ts","role","content","tool_call_id"?,"tool_calls"?,"name"?}]}`。

### DELETE `/api/sessions/{session_id}`

删除该会话流水文件与 TodoStore 状态。响应 `{"deleted": true}`。

### POST `/api/sessions/{session_id}/clear`

清空服务端持有的工作记忆（history），保留流水文件与长期记忆。响应 `{"cleared": true}`。

## 5. 技能

### GET `/api/skills`

查询参数可选 `dirs`（逗号分隔目录，相对路径按 workspace_root 解析）。

响应：
```json
{
  "skills": [{"name","description","tags":[],"path"}],
  "warnings": ["跳过 xxx/SKILL.md: 解码失败"]
}
```

### GET `/api/skills/{name}`

响应 `{"name","body"}`；不存在返回 404。

## 6. MCP

### GET `/api/mcp/servers`

响应：`[{"id","url","enabled","status":"connected\|disconnected\|error","tools":[{"name","description"}]}]`。

### PUT `/api/mcp/servers`

请求：`{"servers":[{"id","url","enabled":true,"timeout_seconds":10}]}`；保存配置到 `data/config.json`，响应保存后的列表。

### POST `/api/mcp/servers/{id}/test`

用该配置握手并 `list_tools`，响应 `{"ok":true,"tools":[...]}` 或 `{"ok":false,"error":"..."}`。

## 7. 记忆

### GET `/api/memory`

响应：
```json
{
  "long_term": "markdown 文本",
  "user_profile": "markdown 文本",
  "episodes": [{"ts","message_count","summary"}]
}
```

## 8. 系统

### GET `/api/health`

响应 `{"status":"ok","version":"1.0.0"}`。
