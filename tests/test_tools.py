from app.core.tools.builtin import BuiltinTools
from app.core.tools.sandbox import (
    decode_output,
    is_dangerous_command,
    resolve_workspace_path,
    truncate,
)


def test_path_sandbox(tmp_path):
    assert resolve_workspace_path(tmp_path, "a/b.txt") == tmp_path / "a" / "b.txt"
    assert "Error" in resolve_workspace_path(tmp_path, "../escape.txt")
    assert "Error" in resolve_workspace_path(tmp_path, str(tmp_path.parent / "x.txt"))


def test_dangerous_command():
    assert is_dangerous_command("rm -rf /")
    assert not is_dangerous_command("python --version")


def test_decode_output():
    assert decode_output("你好".encode("utf-8")).strip() == "你好"
    assert truncate("a" * 100, 10).startswith("a" * 10)
    assert "已截断" in truncate("a" * 100, 10)


def test_read_write_file_and_glob(tmp_path):
    t = BuiltinTools(tmp_path, skill_loader=None, memory=None, todo_store=None)
    assert "写入成功" in t.write_file("sub/a.txt", "内容")
    assert t.read_file("sub/a.txt") == "内容"
    assert "sub/a.txt" in t.glob("**/*.txt")
    assert "Error" in t.read_file("../escape.txt")


def test_run_command_and_skill(tmp_path):
    class FakeSkill:
        def get_content(self, name):
            return f"<skill>{name}</skill>"

    t = BuiltinTools(tmp_path, skill_loader=FakeSkill(), memory=None, todo_store=None)
    out = t.run_command("python --version")
    assert "Python" in out
    assert "Error" in t.run_command("rm -rf /")
    assert t.load_skill("demo") == "<skill>demo</skill>"


def test_memory_tools(tmp_path):
    from app.core.memory import MemoryStore

    memory = MemoryStore(tmp_path / "data" / "memory", tmp_path / "data" / "templates")
    t = BuiltinTools(tmp_path, skill_loader=None, memory=memory, todo_store=None)
    assert "长期记忆" in t.save_memory("测试事实")
    assert "用户档案" in t.save_user_preference("简洁回答")
