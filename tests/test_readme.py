from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def test_readme_names_every_script_and_stays_short():
    text = (REPO / "README.md").read_text()
    for script in sorted((REPO / "scripts").glob("*.py")):
        assert f"scripts/{script.name}" in text, script.name
    assert len(text.splitlines()) <= 150 and "지어낸" in text
    assert "aws-core@claude-plugins-official" in text
    assert all(f"prompts/{p.name}" in text for p in (REPO / "prompts").glob("*.md"))
    assert "에이전트 텔레메트리 (Agent Telemetry)" in text.splitlines()[0]


def test_video_readme_says_what_was_hidden_and_what_each_tool_is_for():
    text = (REPO / "demo_video/README.md").read_text()
    assert all(w in text for w in ("demo-video", "Playwright", "ttyd", "ffmpeg", "Polly", "aws-core", "가렸습니다", "4배", "잘라"))
