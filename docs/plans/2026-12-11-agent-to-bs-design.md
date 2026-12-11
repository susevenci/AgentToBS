# AgentToBS 设计文档

> 由 brainstorming 阶段产出，需求与设计已于 2026-12-11 经用户确认。

**Goal:** 把参考脚本中的工具调用、MCP、技能、计划待办、子智能体、记忆六项能力移植为 FastAPI + React 的 BS 应用，并支持前端配置 LLM 连接。

**Architecture:** 后端 FastAPI 提供 JSON API 与 SSE 聊天流，核心逻辑放在不依赖 HTTP 层的 `app/core`；AgentLoop 复用参考脚本的「assistant(tool_calls) → role=tool 回填」乒乓协议，内置工具、MCP 工具、子智能体共用同一工具空间。前端 React+TS 负责密钥输入（仅 localStorage）、流式渲染与工具时间线。所有文件与命令工具被限制在 `workspace_root` 内。

**Tech Stack:** Python 3.11+、FastAPI、openai SDK、mcp SDK（streamable-http）、pytest；React 18 + Vite + TypeScript。

## 设计要点（确认版）

1. 后端全异步：`AsyncOpenAI` + MCP `ClientSession`，SSE 用 `StreamingResponse`。
2. 会话级状态：TodoStore 与工作记忆按 `session_id` 隔离；流水追加到 `data/sessions/<id>.jsonl`。
3. 系统提示每次请求重建，注入 `MEMORY.md`、`USER.md`、技能清单与当前待办。
4. 工具异常一律转字符串回填；MCP 不可达不影响内置工具。
5. 子智能体并发派发、独立上下文、白名单工具、轮次上限；只回传总结。
6. 记忆压缩：>20 条消息 → 摘要 + episodes 落盘 + 长期记忆重写，保留最近 10 条。
7. 前端三页：设置（测试连接+模型选择）、聊天（流式+工具时间线+Todo）、会话（回看）。
8. 安全：路径解析到工作区内；危险命令拦截；输出截断；API Key 不入盘、不回显。

## 权衡记录

- **选择 streamable-http 而非 stdio**：与参考 `mcp_agent.py` 一致，便于多客户端共享与远程部署；stdio 留待扩展。
- **选择 SSE 而非 WebSocket**：单向流式足够，断线重连与代理兼容性更好。
- **API Key 存前端而非服务端会话**：减少服务端敏感数据留存；代价是每次请求都要带上配置。
- **首版开放命令执行但限制工作区**：保留参考脚本的完整工具能力，同时避免任意路径/命令风险；若后续需要更严格模式，可通过配置项关闭。

## 待办（非首版）

- stdio MCP 传输、模型卡片信息展示、多用户鉴权、工具权限细粒度配置界面、RAG。
