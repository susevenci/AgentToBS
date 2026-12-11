from app.config import MCPServerConfig, Settings


def test_settings_defaults(tmp_path):
    s = Settings(workspace_root=tmp_path)
    assert s.max_steps == 20
    assert s.compact_after == 20
    assert s.keep_recent == 10
    assert s.command_timeout == 30
    assert s.tool_result_max_chars == 20000
    assert s.skills_dirs == ["skills"]


def test_ensure_dirs_creates_memory_templates(tmp_path):
    s = Settings(
        workspace_root=tmp_path,
        memory_dir=tmp_path / "data" / "memory",
        templates_dir=tmp_path / "data" / "templates",
    )
    s.ensure_dirs()
    assert (tmp_path / "data" / "memory" / "MEMORY.md").exists()
    assert (tmp_path / "data" / "templates" / "USER.md").exists()
    assert (tmp_path / "data" / "memory" / "episodes.jsonl").exists()
    assert (tmp_path / "data" / "sessions").is_dir()


def test_mcp_server_config_defaults():
    c = MCPServerConfig(id="local", url="http://127.0.0.1:8765/mcp")
    assert c.enabled is True
    assert c.timeout_seconds == 10
