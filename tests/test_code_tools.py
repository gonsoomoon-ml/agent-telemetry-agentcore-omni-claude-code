import importlib.util
import os
import re
from pathlib import Path

import pytest

import sample_repo

REPO = Path(__file__).resolve().parent.parent
BEFORE = REPO / "demo/before/code_tools.py"


def load(path: Path):
    spec = importlib.util.spec_from_file_location(f"loaded_{path.parent.name}_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_read_file_returns_the_text():
    assert load(BEFORE).read_file(path=sample_repo.ENTRY) == sample_repo.FILES[sample_repo.ENTRY]


@pytest.mark.parametrize("bad", ["nope.c", "../code_tools.py", "/etc/passwd", "mac/../../code_tools.py", ""])
def test_read_file_stays_inside_the_sample_repo(bad):
    out = load(BEFORE).read_file(path=bad)
    assert out.startswith("ERROR: no such file") and "Synthetic sample code" not in out


FIX = REPO / "demo/fix/code_tools.py"
WORKING = REPO / "agents/code_agent/code_tools.py"


def with_search():  # the reference fix when it is there, and the working copy when it has search_code (Claude Code's own fix)
    if os.environ.get("REQUIRE_FIX"):  # the working copy always: a copy without search_code then fails instead of being left out
        return [WORKING]
    return [p for p in (FIX, WORKING) if p.exists() and hasattr(load(p), "search_code")]


needs_fix = pytest.mark.skipif(not FIX.exists(), reason="the reference fix is removed in a rehearsal copy")


@pytest.mark.parametrize("path", with_search())
def test_search_finds_every_expected_point(path):
    lines = load(path).search_code(keywords=["rtx_timer"]).splitlines()
    assert 4 <= len(lines) <= 40
    for file, symbol in sample_repo.EXPECTED_POINTS:
        assert any(l.startswith(f"{file}:") and symbol in l for l in lines), (file, symbol)


@pytest.mark.parametrize("path", with_search())
def test_search_line_format_and_no_match(path):
    mod = load(path)
    assert re.fullmatch(r"[\w/]+\.[ch]:\d+: \[[\w-]+\] .+", mod.search_code(keywords=["RTX_TIMER"]).splitlines()[0])
    assert mod.search_code(keywords=[]) == "no match" and mod.search_code(keywords=[" ", "zzz_nothing"]) == "no match"


@needs_fix
def test_enclosing_symbol():
    snippet = ["#define RTX_MS 8", "static void rtx_arm(int id)", "{", "    wheel_add(id, RTX_MS);", "}"]
    fix = load(FIX)
    assert fix.enclosing_symbol(snippet, 3) == "rtx_arm" and fix.enclosing_symbol(snippet, 0) == "-"


@needs_fix
def test_search_cuts_at_forty_lines():
    out = load(FIX).search_code(keywords=["a"]).splitlines()
    assert len(out) == 40 and re.fullmatch(r"\.\.\. \d+ more matches: use narrower keywords", out[-1])


def test_working_copy_keeps_what_the_agent_imports():  # code_agent.py reads TOOLS and SYSTEM_PROMPT from this file in every state
    mod = load(WORKING)
    assert len(mod.TOOLS) >= 1 and isinstance(mod.SYSTEM_PROMPT, str) and mod.SYSTEM_PROMPT.strip()
    assert callable(getattr(mod, "read_file", None)) or callable(getattr(mod, "search_code", None))


@pytest.mark.parametrize("path", with_search())
def test_most_relevant_lines_come_first(path):
    lines = load(path).search_code(keywords=["harq", "rtx", "timer", "expiry"]).splitlines()[:10]
    for file, symbol in sample_repo.EXPECTED_POINTS:
        assert any(l.startswith(f"{file}:") and symbol in l for l in lines), (file, symbol)


def test_prompts_do_not_hold_an_answer_identifier():
    import code_agent  # agents/code_agent is on the pythonpath
    for prompt in (code_agent.ROLE_PROMPT, load(BEFORE).SYSTEM_PROMPT, load(WORKING).SYSTEM_PROMPT) + (
            (load(FIX).SYSTEM_PROMPT,) if FIX.exists() else ()):
        assert "rtx_timer" not in prompt
