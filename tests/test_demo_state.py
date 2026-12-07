import importlib.util
import shutil
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
if not (REPO / "demo/fix/code_tools.py").exists():
    pytest.skip("the reference fix is removed in a rehearsal copy", allow_module_level=True)

sys.path.insert(0, str(REPO / "scripts"))
import demo_state  # noqa: E402


@pytest.fixture(autouse=True)
def working_copy(tmp_path, monkeypatch):
    copy = tmp_path / "code_tools.py"
    shutil.copyfile(REPO / "demo/before/code_tools.py", copy)
    monkeypatch.setattr(demo_state, "WORKING", copy)


def test_switch_and_status():
    assert demo_state.current() == "before"
    demo_state.switch("after")
    assert demo_state.current() == "after"
    demo_state.switch("before")
    assert demo_state.current() == "before"
    demo_state.WORKING.write_text(demo_state.WORKING.read_text() + "\n# edited\n")
    assert demo_state.current() == "modified"
