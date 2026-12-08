from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def test_readme_names_every_script_and_stays_short():
    text = (REPO / "README.md").read_text()
    for script in sorted((REPO / "scripts").glob("*.py")):
        assert f"scripts/{script.name}" in text, script.name
    assert len(text.splitlines()) <= 180 and "지어낸" in text
    assert "aws-core@claude-plugins-official" in text
    assert all(f"prompts/{p.name}" in text for p in (REPO / "prompts").glob("*.md"))
    assert "에이전트 텔레메트리 (Agent Telemetry)" in text.splitlines()[0]

