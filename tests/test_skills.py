from app.core.skills import SkillLoader


def test_scan_frontmatter_and_fallback_name(tmp_path):
    d = tmp_path / "skills"
    (d / "alpha").mkdir(parents=True)
    (d / "alpha" / "SKILL.md").write_text(
        "---\nname: alpha\ndescription: 示例技能\ntags: [demo, test]\n---\n正文内容",
        encoding="utf-8",
    )
    (d / "beta").mkdir()
    (d / "beta" / "SKILL.md").write_text("无 frontmatter 正文", encoding="utf-8")

    loader = SkillLoader([d])
    descriptions = loader.get_descriptions()
    assert descriptions.count("- alpha") == 1
    assert "示例技能" in descriptions
    assert "[demo, test]" in descriptions
    assert "beta" in loader.skills
    assert "正文内容" in loader.get_content("alpha")


def test_unknown_skill_lists_available(tmp_path):
    loader = SkillLoader([tmp_path])
    assert "Available" in loader.get_content("missing")


def test_missing_directory_yields_empty_list(tmp_path):
    loader = SkillLoader([tmp_path / "nope"])
    assert loader.get_descriptions() == "(no skills available)"
