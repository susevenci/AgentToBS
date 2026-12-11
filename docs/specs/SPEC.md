# AgentToBS 功能规格说明书（SPEC）

- 版本：v1.0
- 日期：2026-12-11
- 状态：已确认设计，待实现
- 参考实现：`e:/ZJH/Learning/LLMCode/Plan_todolist/step08b_plan_todolist_simple.py`、`subagent/step09b_subagent_simple.py`、`Memory/step07b_memory_Teacher.py`、`MCP/`

## 1. 目标与范围

把命令行版 Agent 的六项基础能力移植到浏览器/服务器（BS）架构的 Web 界面上，并支持在前端配置大模型连接参数。首版只做「基础任务」，扩展功能在基础任务验收通过后再迭代。

不在首版范围：用户注册与鉴权、多租户、向量数据库 RAG、模型微调、把 API Key 持久化到服务端数据库。

## 2. 术语

| 术语 | 含义 |
| --- | --- |
| AgentLoop | 服务端的一次会话回合：模型回复 → tool_calls → 工具执行 → 回填结果 → 继续推理，直到无工具调用或达最大步数 |
| 内置工具 | 服务端直接实现并执行的函数（文件读写、命令、网页抓取、技能加载、待办、记忆等） |
| MCP 工具 | 外部 MCP Server 暴露的工具，经 `streamable-http` 连接，转成 OpenAI tools  schema 后加入同一工具空间 |
| 工作区 | 服务端配置的一个根目录，文件与命令类工具的活动范围，以 `workspace_root` 表示 |
| 会话 | 一次浏览器对话，以 `session_id` 标识，消息持久化到 `data/sessions/<id>.jsonl` |
| 子智能体 | 拥有独立消息上下文、受限工具白名单与最大轮次的临时 Agent，只向主 Agent 回传总结文本 |

## 3. 功能需求

### FR-01 工具调用（基础）

1. 系统维护工具注册表，每个工具声明 `name`、`description`、`parameters`（JSON Schema）与执行函数。
2. AgentLoop 一次请求可携带多个 tool_calls；执行结果必须按 `tool_call_id` 一一回填，顺序与模型返回的 `message.tool_calls` 一致。
3. assistant 消息中的 `tool_calls` 必须原样回填进消息历史，不得丢弃或改写。
4. 工具执行异常转成错误字符串作为工具结果返回，不得中断 AgentLoop。
5. 首版内置工具：`run_command`、`web_fetch`、`read_file`、`write_file`、`glob`、`load_skill`、`add_todo`、`set_todo_status`、`list_todos`、`save_memory`、`save_user_preference`、`dispatch_subagent`。
6. 前端以时间线形式展示每次工具调用的名称、参数、结果与耗时。

### FR-02 MCP 接入

1. 支持配置一个或多个 MCP Server，传输方式为 `streamable-http`，地址为完整 URL（如 `http://127.0.0.1:8765/mcp`）。
2. 连接握手后调用 `list_tools`，把 `name/description/input_schema` 转成 OpenAI `{"type":"function","function":{...}}` 结构。
3. MCP 工具与内置工具同名时，MCP 工具不得覆盖内置工具；冲突项记录告警并跳过 MCP 工具。
4. 调用 MCP 工具时从 `CallToolResult.content` 中提取文本内容回填；无文本块时回填结构化内容的 JSON 字符串。
5. MCP Server 不可达、握手失败或调用超时，其工具不阻止其余工具与内置功能正常使用；错误作为工具结果回传。
6. 前端可配置 MCP Server 地址列表，并查看每个服务的连接状态与工具清单。

### FR-03 技能（Skill）扫描与加载

1. 支持配置一个或多个技能目录路径（相对路径按 `workspace_root` 解析）。
2. 递归扫描每个目录下所有 `SKILL.md`，使用 UTF-8 读取。
3. 解析 YAML frontmatter（`---` 包裹），取 `name`、`description`、`tags`；无 frontmatter 时 `name` 取父目录名，正文为全文。
4. 技能清单（名称+简介）注入系统提示；`load_skill(skill_name)` 返回技能正文。
5. 中文 Windows 下不得以系统默认 GBK 解码 UTF-8 文件。
6. 扫描失败的单文件不得导致整个服务不可用；跳过并在接口中返回告警。

### FR-04 计划按步骤执行（plan_to_do）

1. 每个会话持有独立的 TodoStore，任务结构：`{id, content, status}`，状态为 `pending | in_progress | completed`。
2. `add_todo(content)` 自动编号追加；`set_todo_status(id, status)` 更新状态，同一时刻最多一个 `in_progress`（设置新的会自动把旧的退回 `pending`）；`list_todos()` 返回汇总与渲染文本。
3. 模型给出最终文本回答时若仍有未完成任务，AgentLoop 追加一条提醒 user 消息，要求继续执行，直到全部完成或达到安全上限。
4. 全部完成后清空清单，前端展示最终计划状态。
5. 简单问答不强制建清单，由模型自行判断。

### FR-05 子智能体（subagent）

1. `dispatch_subagent(task, agent_type, purpose?)` 启动独立上下文：独立 system prompt + 独立 messages，与主会话历史隔离。
2. 身份白名单首版两种：`tanshi`（只读：web_fetch/read_file/glob/load_skill/run_command[只读命令]）与 `yingzao`（可读写 + 命令）。
3. 子智能体不得再派子智能体；最大轮次可配置（默认 `tanshi` 12、`yingzao` 20）。
4. 多个 dispatch 在同一 assistant 消息中并发执行，只把每段总结作为 tool result 回填主会话。
5. 前端能在时间线中区分主 Agent 与子智能体的工具事件。

### FR-06 记忆系统与会话留存

1. 每个会话消息（user/assistant/tool）追加写入 `data/sessions/<session_id>.jsonl`，含时间戳、角色、内容、`tool_call_id` 等元数据。
2. 长期记忆 `data/memory/MEMORY.md` 与用户档案 `data/templates/USER.md`：模型通过 `save_memory` / `save_user_preference` 追加带时间戳的条目；系统提示每次请求实时重读。
3. 情景记忆 `data/memory/episodes.jsonl`：工作记忆超阈值（默认 20 条）时，把老消息交给模型总结，保存「摘要 + 被压缩原文 + 时间戳 + 消息数」。
4. 压缩时由模型判断长期记忆的新增/更新/删除，重写 `MEMORY.md`；失败时保留原文不动。
5. 新 history = 原 system + 「早期对话摘要」system + 最近 N 条原文（默认 10）。
6. 前端会话页可列出会话、按 ID 回看流水；长期记忆与用户档案可查看，可手动清空当前会话上下文。

### FR-07 扩展：前端大模型配置与连通性测试

1. 设置页可填写 `base_url` 与 `API Key`，点击「测试连接」调用 OpenAI 兼容的 `GET {base_url}/models`。
2. 测试成功后展示模型 ID 列表供选择；选中项作为后续聊天请求中的 `model` 字段。
3. API Key 只存浏览器 `localStorage`，不写入服务端文件或日志；服务端仅在当前请求内构造临时客户端。
4. 连接失败展示明确错误（超时、401、DNS、格式错误等），不得把 Key 回显到界面错误文案。
5. 允许为空 Key（本地 Ollama 等场景），服务端用占位值构造客户端。

## 4. 非功能需求

- **NFR-01 安全**：文件读写与 glob 路径必须解析到 `workspace_root` 内；符号链接穿越视为越界。`run_command` 设固定工作目录与超时（默认 30s），拦截高危命令模式（如 `rm -rf /`、`format`、`mkfs`、`del /f /s /q`）；命令执行默认开启，但仅在工作区内生效。所有工具调用写审计日志。
- **NFR-02 流式**：`/api/chat` 用 SSE 推送事件，前端可增量显示文本与工具状态。
- **NFR-03 可测试**：核心逻辑不依赖 FastAPI 请求对象，便于用 pytest + FakeLLM（httpx MockTransport）单测。
- **NFR-04 跨平台**：Windows 下命令输出按系统编码优先解码，失败再按 UTF-8 容错。
- **NFR-05 上限保护**：AgentLoop 最大步数默认 20；单次工具结果默认截断 20000 字符；压缩阈值与保留条数可配置。

## 5. 验收标准

1. 前端空配置状态可填写任意 OpenAI 兼容端点，测试连接后能选择模型并成功对话。
2. 一次「抓网页 → 写文件」的多步骤请求中，前端能看到 plan 状态变化与工具调用时间线，最终回答在清单全绿后出现。
3. 连接外部 MCP Server 后，其工具出现在可选工具中并可由模型调用。
4. 在任一技能目录放入含 frontmatter 的 `SKILL.md`，前端技能列表可见，模型可加载其正文。
5. 派发多个子智能体时，主会话只收到简短总结，子智能体过程事件可独立查看。
6. 刷新页面后会话历史可回看，长期记忆在下一轮系统提示中生效。
7. `pytest` 全绿，前端 `npm run build` 成功。
