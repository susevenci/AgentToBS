import asyncio
import json

from app.core.tools.base import make_tool


def _build_subagent_prompt(title: str, duty: str, boundary: str) -> str:
    return (
        f"你是{title}，奉主代理之命专办一件差事。\n"
        f"- 职司：{duty}\n"
        f"- 边界：{boundary}\n"
        "- 用工具尽快把差事办妥，最后用一段简短中文向主代理回禀结果。\n"
        "- 只回禀结论和关键信息，不要复述每一步细节。\n"
        "- 你不能再派遣其他子智能体，所有差事自己调用工具完成。"
    )


SUBAGENT_SPECS = {
    "tanshi": {
        "title": "侦察兵",
        "system_prompt": _build_subagent_prompt(
            "侦察兵",
            "查访资料：抓网页、看文件、跑只读命令、搜罗信息。",
            "只读不写；不得修改任何文件，只把查到的结论回禀主代理。",
        ),
        "tools": ["run_command", "web_fetch", "load_skill", "read_file", "glob"],
        "max_turns": 12,
    },
    "yingzao": {
        "title": "营造工",
        "system_prompt": _build_subagent_prompt(
            "营造工",
            "动手实现：改文件、写文件、跑命令验收。",
            "可读写可执行；动手前先看清现状，回禀时说明改了什么、结果如何。",
        ),
        "tools": [
            "run_command",
            "web_fetch",
            "load_skill",
            "read_file",
            "write_file",
            "glob",
        ],
        "max_turns": 20,
    },
}


def resolve_subagent_type(agent_type: str) -> str:
    normalized = (agent_type or "yingzao").strip()
    return normalized if normalized in SUBAGENT_SPECS else "yingzao"


class SubagentRunner:
    """子智能体：独立上下文 + 工具白名单 + 轮次上限，只回传总结。"""

    def __init__(self, llm, model: str, tool_executor, tool_schemas=None, on_event=None):
        self.llm = llm
        self.model = model
        self.tool_executor = tool_executor
        self.tool_schemas = tool_schemas or {}
        self.on_event = on_event or (lambda *args, **kwargs: None)
        self.counter = 0

    def _schemas_for(self, spec: dict) -> list[dict]:
        return [self.tool_schemas[name] for name in spec["tools"] if name in self.tool_schemas]

    async def run(self, task: str, agent_type: str = "yingzao", purpose: str = "") -> str:
        self.counter += 1
        subagent_id = f"sub-{self.counter}"
        agent_type = resolve_subagent_type(agent_type)
        spec = SUBAGENT_SPECS[agent_type]
        self.on_event(
            "subagent",
            {"id": subagent_id, "type": agent_type, "status": "running", "purpose": purpose},
        )

        messages = [
            {"role": "system", "content": spec["system_prompt"]},
            {"role": "user", "content": task},
        ]

        for _ in range(spec["max_turns"]):
            response = await self.llm.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=self._schemas_for(spec),
            )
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
            messages.append(assistant_message)

            if not message.tool_calls:
                summary = message.content or ""
                self.on_event(
                    "subagent",
                    {"id": subagent_id, "type": agent_type, "status": "done", "summary": summary},
                )
                return summary

            for tc in message.tool_calls:
                name = tc.function.name
                try:
                    args = json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError as exc:
                    content = f"Error: 工具参数不是合法 JSON: {exc}"
                else:
                    if name not in spec["tools"]:
                        content = f"Error: 工具 '{name}' 不在子智能体白名单内。"
                    else:
                        content = self.tool_executor(name, args)
                        if not isinstance(content, str):
                            content = str(content)
                messages.append(
                    {"role": "tool", "tool_call_id": tc.id, "content": content}
                )

        summary = "（子智能体未能在限定回合内办妥差事）"
        self.on_event(
            "subagent",
            {"id": subagent_id, "type": agent_type, "status": "timeout", "summary": summary},
        )
        return summary

    async def run_many(self, tasks: list[dict]) -> list[str]:
        """并发派发多个子智能体，返回与输入顺序一致的总结列表。"""
        return await asyncio.gather(
            *[
                self.run(
                    task=item["task"],
                    agent_type=item.get("agent_type", "yingzao"),
                    purpose=item.get("purpose", ""),
                )
                for item in tasks
            ]
        )


def subagent_tool_schemas() -> dict[str, dict]:
    """子智能体可用的工具声明（与内置工具名对齐）。"""
    return {
        "run_command": make_tool(
            "run_command", "在终端执行一条 shell 命令并返回输出",
            {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]},
        ),
        "web_fetch": make_tool(
            "web_fetch", "获取指定 URL 的网页内容",
            {"type": "object", "properties": {
                "url": {"type": "string"},
                "extract_mode": {"type": "string"},
                "max_chars": {"type": "integer"},
            }, "required": ["url"]},
        ),
        "read_file": make_tool(
            "read_file", "读取本地文件内容",
            {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
        ),
        "write_file": make_tool(
            "write_file", "写入文件内容",
            {"type": "object", "properties": {
                "path": {"type": "string"}, "content": {"type": "string"},
            }, "required": ["path", "content"]},
        ),
        "glob": make_tool(
            "glob", "按 glob 模式搜索工作区文件",
            {"type": "object", "properties": {"pattern": {"type": "string"}}, "required": ["pattern"]},
        ),
        "load_skill": make_tool(
            "load_skill", "加载技能正文",
            {"type": "object", "properties": {"skill_name": {"type": "string"}}, "required": ["skill_name"]},
        ),
    }
