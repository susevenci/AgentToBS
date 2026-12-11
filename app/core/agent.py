import asyncio
import json
import threading
import time
from datetime import datetime
from pathlib import Path

from app.config import Settings
from app.core.events import sse
from app.core.memory import MemoryStore
from app.core.skills import SkillLoader
from app.core.subagent import SubagentRunner, subagent_tool_schemas
from app.core.tools.base import ToolRegistry, make_tool
from app.core.tools.builtin import BuiltinTools
from app.core.tools.mcp_bridge import MCPBridge
from app.core.tools.todo import TodoStore


def _make_tool(name: str, description: str, parameters: dict) -> dict:
    return make_tool(name, description, parameters)


BUILTIN_SCHEMAS = {
    **subagent_tool_schemas(),
    "add_todo": _make_tool(
        "add_todo",
        "在待办清单末尾追加一条任务，自动编号，初始状态 pending。多步骤任务先逐条添加。",
        {
            "type": "object",
            "properties": {"content": {"type": "string"}},
            "required": ["content"],
        },
    ),
    "set_todo_status": _make_tool(
        "set_todo_status",
        "修改指定编号任务的状态；开始做设为 in_progress，完成设为 completed，同一时刻最多一个 in_progress。",
        {
            "type": "object",
            "properties": {
                "todo_id": {"type": "integer"},
                "status": {"type": "string", "enum": ["pending", "in_progress", "completed"]},
            },
            "required": ["todo_id", "status"],
        },
    ),
    "list_todos": _make_tool(
        "list_todos", "查看当前待办清单及各任务状态。",
        {"type": "object", "properties": {}},
    ),
    "save_memory": _make_tool(
        "save_memory", "把值得长期保留的事实或进行中的事项记入长期记忆。",
        {
            "type": "object",
            "properties": {"note": {"type": "string"}},
            "required": ["note"],
        },
    ),
    "save_user_preference": _make_tool(
        "save_user_preference", "把用户的偏好或习惯记入用户档案。",
        {
            "type": "object",
            "properties": {"preference": {"type": "string"}},
            "required": ["preference"],
        },
    ),
    "dispatch_subagent": _make_tool(
        "dispatch_subagent",
        "派遣子智能体独立办理过程冗长的差事，只回传简短总结。"
        "查资料/只读用 tanshi，写文件/动手实现用 yingzao。",
        {
            "type": "object",
            "properties": {
                "task": {"type": "string", "description": "要做什么、返回什么格式的总结"},
                "agent_type": {"type": "string", "enum": ["tanshi", "yingzao"]},
                "purpose": {"type": "string"},
            },
            "required": ["task", "agent_type"],
        },
    ),
}


def _messages_to_text(messages: list[dict]) -> str:
    lines = []
    for message in messages:
        if message.get("role") == "assistant" and message.get("tool_calls"):
            names = [tc["function"]["name"] for tc in message["tool_calls"]]
            lines.append(f"assistant: (调用了工具 {', '.join(names)})")
        else:
            lines.append(f"{message.get('role')}: {message.get('content') or ''}")
    return "\n".join(lines)


def _strip_code_fence(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        text = text.rsplit("```", 1)[0] if text.rstrip().endswith("```") else text
    return text.strip()


SYSTEM_PROMPT_TEMPLATE = """你是一个严谨、实用的中文 AI 助手，通过工具帮助用户完成任务。

【行事规矩】
1. 多步骤任务：先用 add_todo 逐条列出计划，按编号从小到大执行；开始某步前设为 in_progress，完成后立即设为 completed，同一时刻只许一项 in_progress。
2. 简单问答不必建清单，直接回答。
3. 遇到不熟悉的专题，先调用 load_skill 加载对应技能知识。
4. 过程冗长、细节繁多的差事（批量查网页、批量读文件、动手改文件）用 dispatch_subagent 派子智能体，只取回简短总结。
5. 用户说出值得长期记住的事实或偏好时，调用 save_memory / save_user_preference 记录。
6. 工具失败时根据错误信息调整策略，不要重复无意义的调用。
7. 始终使用中文回复，给出结论和必要的依据。

【长期记忆】
{memory}

【用户档案】
{user}

【今日情景记忆】
{episode}

【可用技能】
{skills}

【当前待办】
{todos}
"""


class AgentLoop:
    """一次会话回合的核心循环：模型推理 → 工具执行 → 结果回填 → 继续推理。"""

    def __init__(
        self,
        llm,
        model: str,
        workspace_root: Path | str,
        settings: Settings | None = None,
        memory: MemoryStore | None = None,
        skill_loader: SkillLoader | None = None,
        bridges: list[MCPBridge] | None = None,
        on_event=None,
    ):
        self.llm = llm
        self.model = model
        self.workspace_root = Path(workspace_root).resolve()
        self.settings = settings or Settings(workspace_root=self.workspace_root)
        self.memory = memory or MemoryStore(
            self.settings.memory_dir,
            self.settings.templates_dir,
            self.settings.sessions_dir,
        )
        self.skill_loader = skill_loader or SkillLoader(
            self.settings.skills_dirs, workspace_root=self.workspace_root
        )
        self.bridges = bridges or []
        self.on_event = on_event or (lambda *args, **kwargs: None)
        self.tools = ToolRegistry()
        self.todo = TodoStore()
        self.history: list[dict] = []
        self._cancelled = threading.Event()
        self._mcp_tools: dict[str, MCPBridge] = {}

        builtin = BuiltinTools(
            self.workspace_root,
            skill_loader=self.skill_loader,
            memory=self.memory,
            todo_store=self.todo,
            command_timeout=self.settings.command_timeout,
            result_max_chars=self.settings.tool_result_max_chars,
            dangerous_patterns=self.settings.dangerous_command_patterns,
        )
        tool_bindings = {
            "run_command": lambda a: builtin.run_command(a.get("command", "")),
            "web_fetch": lambda a: builtin.web_fetch(
                a.get("url", ""),
                a.get("extract_mode", "text"),
                a.get("max_chars", 8000),
            ),
            "read_file": lambda a: builtin.read_file(a.get("path", "")),
            "write_file": lambda a: builtin.write_file(a.get("path", ""), a.get("content", "")),
            "glob": lambda a: builtin.glob(a.get("pattern", "")),
            "load_skill": lambda a: builtin.load_skill(a.get("skill_name", "")),
        }
        for name, handler in tool_bindings.items():
            self.tools.register(BUILTIN_SCHEMAS[name], handler)
        self.tools.register(
            BUILTIN_SCHEMAS["save_memory"], lambda args: builtin.save_memory(args.get("note", ""))
        )
        self.tools.register(
            BUILTIN_SCHEMAS["save_user_preference"],
            lambda args: builtin.save_user_preference(args.get("preference", "")),
        )
        self.tools.register(
            BUILTIN_SCHEMAS["add_todo"], lambda args: self.todo.add(args.get("content", ""))
        )
        self.tools.register(
            BUILTIN_SCHEMAS["set_todo_status"],
            lambda args: self.todo.set_status(args.get("todo_id", 0), args.get("status", "")),
        )
        self.tools.register(BUILTIN_SCHEMAS["list_todos"], lambda args: self.todo.list())
        # dispatch_subagent 的调用在 run 循环里被特殊拦截，此处仅注册 schema 供模型发现
        self.tools.register(
            BUILTIN_SCHEMAS["dispatch_subagent"],
            lambda args: "Error: dispatch_subagent 由主循环直接处理，不应在此执行。",
        )

        self.subagents = SubagentRunner(
            self.llm,
            self.model,
            self._execute_tool_sync,
            subagent_tool_schemas(),
            self.on_event,
        )
        self.history = [{"role": "system", "content": self.build_system_prompt()}]

    def build_system_prompt(self) -> str:
        episode_file = self.settings.memory_dir / f"{datetime.now():%Y-%m-%d}.md"
        episode = (
            episode_file.read_text(encoding="utf-8")
            if episode_file.exists()
            else "(今天还没有情景记忆)"
        )
        return SYSTEM_PROMPT_TEMPLATE.format(
            memory=self.memory.read_memory(),
            user=self.memory.read_user(),
            episode=episode,
            skills=self.skill_loader.get_descriptions(),
            todos=self.todo.list(),
        )

    async def setup_mcp(self) -> None:
        """连接配置的 MCP Server，把工具加入工具空间；冲突与失败只记录告警。"""
        for bridge in self.bridges:
            await bridge.connect()
            if bridge.error:
                self.on_event("error", {"message": f"MCP {bridge.url} 连接失败: {bridge.error}"})
                continue
            for schema in bridge.openai_tools():
                name = schema["function"]["name"]
                if name in self.tools.names() or name in self._mcp_tools:
                    self.on_event(
                        "error",
                        {"message": f"MCP 工具 '{name}' 与已有工具重名，已跳过"},
                    )
                    continue
                self._mcp_tools[name] = bridge
                self.tools.register(schema, lambda args, n=name: f"调用 MCP 工具 {n} 请使用异步通道")

    async def close(self) -> None:
        for bridge in self.bridges:
            await bridge.close()

    def cancel(self) -> None:
        self._cancelled.set()

    def all_schemas(self) -> list[dict]:
        return self.tools.schemas()

    def _execute_tool_sync(self, name: str, args: dict) -> str:
        return self.tools.execute(name, args)

    async def _execute_tool(self, name: str, args: dict) -> str:
        bridge = self._mcp_tools.get(name)
        if bridge is not None:
            return await bridge.call_tool(name, args)
        return self._execute_tool_sync(name, args)

    def _append(self, message: dict, session_id: str) -> None:
        self.history.append(message)
        self.memory.append_history(session_id, message)

    async def _compact(self) -> None:
        if len(self.history) <= self.settings.compact_after:
            return
        old_messages = self.history[1 : -self.settings.keep_recent]
        recent_messages = self.history[-self.settings.keep_recent :]
        if not old_messages:
            return
        old_text = _messages_to_text(old_messages)
        try:
            response = await self.llm.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "你是对话摘要员。把下面的对话浓缩成不超过 500 字的纯文本摘要，"
                            "重点保留用户目标、已完成动作与未完成事项。只输出摘要本身。"
                        ),
                    },
                    {"role": "user", "content": old_text},
                ],
            )
            summary = (response.choices[0].message.content or "").strip()
        except Exception:
            return
        if not summary:
            return
        self.memory.append_episode(summary, old_messages)
        await self._update_longterm_memory(old_text)
        self.history = [
            self.history[0],
            {"role": "system", "content": f"[以下是早期对话的摘要]\n{summary}"},
        ] + recent_messages

    async def _update_longterm_memory(self, old_text: str) -> None:
        try:
            response = await self.llm.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "你是记忆管理员。根据【当前长期记忆】和【刚被压缩的对话】判断新增、"
                            "更新、删除与忽略的信息，直接输出更新后的 MEMORY.md 全文，"
                            "第一行固定为『# 长期记忆』。禁止代码块与解释。"
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            f"【当前长期记忆】\n{self.memory.read_memory()}\n\n"
                            f"【刚被压缩的对话】\n{old_text}"
                        ),
                    },
                ],
            )
            raw = response.choices[0].message.content or ""
        except Exception:
            return
        new_memory = _strip_code_fence(raw)
        if new_memory:
            self.memory.write_memory(new_memory)

    async def run(
        self,
        user_message: str,
        session_id: str = "default",
        temperature: float | None = None,
    ) -> dict:
        """执行一个用户回合，返回最终文本、步数与完成状态。"""
        self._cancelled.clear()
        self.history[0] = {"role": "system", "content": self.build_system_prompt()}
        self._append({"role": "user", "content": user_message}, session_id)

        for step in range(1, self.settings.max_steps + 1):
            if self._cancelled.is_set():
                return {"final": "（用户已取消）", "steps": step - 1, "completed": False}

            self.history[0] = {"role": "system", "content": self.build_system_prompt()}
            kwargs = {
                "model": self.model,
                "messages": self.history,
                "tools": self.all_schemas(),
            }
            if temperature is not None:
                kwargs["temperature"] = temperature
            response = await self.llm.chat.completions.create(**kwargs)
            message = response.choices[0].message

            assistant_message = {"role": "assistant", "content": message.content}
            if message.tool_calls:
                assistant_message["tool_calls"] = [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                    for tc in message.tool_calls
                ]
            self._append(assistant_message, session_id)
            self.history[0] = {"role": "system", "content": self.build_system_prompt()}

            if not message.tool_calls:
                final = message.content or ""
                self.on_event("token", {"delta": final})
                if self.todo.has_unfinished():
                    reminder = (
                        "任务尚未全部完成，请继续执行计划并用 set_todo_status 更新状态：\n"
                        + self.todo.list()
                    )
                    self._append({"role": "user", "content": reminder}, session_id)
                    continue
                if self.todo.items:
                    self.todo.clear()
                    self.on_event("todo", {"todos": self.todo.items})
                await self._compact()
                return {"final": final, "steps": step, "completed": True}

            results: dict[str, str] = {}
            dispatch_blocks = [
                tc for tc in message.tool_calls
                if tc.function.name == "dispatch_subagent"
            ]
            normal_blocks = [
                tc for tc in message.tool_calls
                if tc.function.name != "dispatch_subagent"
            ]

            def parse_args(tc):
                try:
                    return json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError as exc:
                    return {"_error": f"参数不是合法 JSON: {exc}"}

            for tc in normal_blocks:
                name = tc.function.name
                args = parse_args(tc)
                self.on_event(
                    "tool_call",
                    {"id": tc.id, "name": name, "args": args, "source": "mcp" if name in self._mcp_tools else "builtin", "agent": "main"},
                )
                started = time.monotonic()
                content = (
                    f"Error: {args['_error']}" if "_error" in args
                    else await self._execute_tool(name, args)
                )
                self.on_event(
                    "tool_result",
                    {
                        "id": tc.id,
                        "name": name,
                        "content": content,
                        "elapsed_ms": int((time.monotonic() - started) * 1000),
                    },
                )
                results[tc.id] = content
                if name in ("add_todo", "set_todo_status", "list_todos"):
                    self.on_event("todo", {"todos": list(self.todo.items)})

            if dispatch_blocks:
                tasks = []
                for tc in dispatch_blocks:
                    args = parse_args(tc)
                    self.on_event(
                        "tool_call",
                        {"id": tc.id, "name": "dispatch_subagent", "args": args, "source": "builtin", "agent": "main"},
                    )
                    if "_error" in args:
                        results[tc.id] = f"Error: {args['_error']}"
                    else:
                        tasks.append(
                            (
                                tc.id,
                                {
                                    "task": args.get("task", ""),
                                    "agent_type": args.get("agent_type", "yingzao"),
                                    "purpose": args.get("purpose", ""),
                                },
                            )
                        )
                if tasks:
                    summaries = await self.subagents.run_many([task for _, task in tasks])
                    for (call_id, _), summary in zip(tasks, summaries):
                        results[call_id] = summary
                        self.on_event(
                            "tool_result",
                            {"id": call_id, "name": "dispatch_subagent", "content": summary, "elapsed_ms": 0},
                        )

            for tc in message.tool_calls:
                name = tc.function.name
                self._append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "name": name,
                        "content": results.get(tc.id, "Error: 未执行的工具调用"),
                    },
                    session_id,
                )

        final = "（达到最大步数，已停止）"
        self.on_event("error", {"message": final})
        return {"final": final, "steps": self.settings.max_steps, "completed": False}

    async def stream(
        self,
        user_message: str,
        session_id: str = "default",
        temperature: float | None = None,
    ):
        """把 run() 产生的事件转成 SSE 文本帧逐帧产出。"""
        queue: asyncio.Queue = asyncio.Queue()
        previous = self.on_event

        def emit(event: str, data: dict) -> None:
            queue.put_nowait(sse(event, data))

        self.on_event = emit
        task = asyncio.create_task(
            self.run(user_message, session_id=session_id, temperature=temperature)
        )
        try:
            while True:
                try:
                    frame = queue.get_nowait()
                except asyncio.QueueEmpty:
                    if task.done():
                        break
                    await asyncio.sleep(0.01)
                    continue
                yield frame
            result = await task
            yield sse(
                "done",
                {
                    "session_id": session_id,
                    "steps": result["steps"],
                    "completed": result["completed"],
                },
            )
        finally:
            self.on_event = previous
