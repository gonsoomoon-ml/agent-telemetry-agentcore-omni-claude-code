from pathlib import Path

from telemetry_demo import config

REPO = Path(__file__).resolve().parent.parent
PROMPTS = sorted((REPO / "prompts").glob("*.md"))


def test_three_short_prompts():
    assert [p.name for p in PROMPTS] == ["1-find-cause.md", "2-fix-and-redeploy.md", "3-create-alert.md"]
    assert all(len([l for l in p.read_text().splitlines() if l.strip()]) <= 5 for p in PROMPTS)


def test_first_prompt_does_not_give_the_answer_away():
    text = PROMPTS[0].read_text()
    assert "Omni" in text and not any(w in text for w in ("read_file", "search_code", "code_tools", "한 건"))


def test_alert_prompt_names_the_threshold():
    assert f"{config.ALERT_INPUT_TOKENS:,}" in PROMPTS[2].read_text()


def test_claude_md_is_short_and_says_the_rules():
    text = (REPO / "CLAUDE.md").read_text()
    assert len(text.splitlines()) <= 30 and "uv run pytest -q" in text and "us-west-2" in text
    assert "account" in text.lower() and "aws cli" in text.lower()
