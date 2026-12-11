from app.core.memory import MemoryStore, json_safe


def make_store(tmp_path):
    return MemoryStore(tmp_path / "data" / "memory", tmp_path / "data" / "templates")


def test_append_history_and_read(tmp_path):
    m = make_store(tmp_path)
    m.append_history("s1", {"role": "user", "content": "你好"})
    m.append_history(
        "s1",
        {"role": "assistant", "content": "在的", "tool_calls": [{"id": "1"}]},
    )
    recs = m.read_session("s1")
    assert [r["role"] for r in recs] == ["user", "assistant"]
    assert recs[1]["tool_calls"][0]["id"] == "1"
    assert recs[0]["ts"]


def test_list_and_delete_sessions(tmp_path):
    m = make_store(tmp_path)
    m.append_history("s1", {"role": "user", "content": "问题一"})
    m.append_history("s2", {"role": "user", "content": "问题二"})
    sessions = m.list_sessions()
    assert len(sessions) == 2
    assert sessions[0]["message_count"] == 1
    assert sessions[0]["preview"] in ("问题一", "问题二")
    m.delete_session("s1")
    assert m.read_session("s1") == []


def test_append_memory_is_additive(tmp_path):
    m = make_store(tmp_path)
    m.append_memory("第一条")
    m.append_memory("第二条")
    text = m.read_memory()
    assert "第一条" in text and "第二条" in text


def test_append_user_and_write_memory(tmp_path):
    m = make_store(tmp_path)
    m.append_user("喜欢表格")
    assert "喜欢表格" in m.read_user()
    m.write_memory("# 长期记忆\n新内容\n")
    assert "新内容" in m.read_memory()


def test_append_episode(tmp_path):
    m = make_store(tmp_path)
    m.append_episode("摘要", [{"role": "user", "content": "老对话"}])
    ep = m.read_episodes()[0]
    assert ep["metadata"]["summary"] == "摘要"
    assert ep["content"][0]["content"] == "老对话"


def test_json_safe_handles_unknown():
    assert isinstance(json_safe(object()), str)
    assert json_safe([1, {"a": True}]) == [1, {"a": True}]
