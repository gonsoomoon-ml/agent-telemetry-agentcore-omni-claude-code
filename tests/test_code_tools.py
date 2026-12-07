import importlib.util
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


def test_before_copy_is_the_starting_state():
    assert BEFORE.read_bytes() == (REPO / "agents/code_agent/code_tools.py").read_bytes()
