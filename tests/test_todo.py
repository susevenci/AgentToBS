from app.core.tools.todo import TodoStore, render_todos


def test_add_and_single_in_progress():
    s = TodoStore()
    s.add("第一步")
    s.add("第二步")
    s.set_status(1, "in_progress")
    s.set_status(2, "in_progress")
    assert s.items[0]["status"] == "pending"
    assert s.items[1]["status"] == "in_progress"
    assert "[~] 2." in render_todos(s.items)


def test_invalid_status_and_missing_id():
    s = TodoStore()
    s.add("任务")
    assert "Error" in s.set_status(1, "done")
    assert "Error" in s.set_status(99, "completed")


def test_list_and_has_unfinished_and_clear():
    s = TodoStore()
    s.add("任务")
    assert s.has_unfinished()
    listing = s.list()
    assert "total=1" in listing and "pending=1" in listing
    s.set_status(1, "completed")
    assert not s.has_unfinished()
    assert "[x] 1." in render_todos(s.items)
    s.clear()
    assert s.items == []


def test_add_requires_content():
    s = TodoStore()
    assert "Error" in s.add("   ")
