import sys

import pytest

from telemetry_demo import config

sys.path.insert(0, str(config.REPO / "scripts"))
import invoke  # noqa: E402


def test_all_goes_on_after_a_failed_question_and_exits_1(monkeypatch, capsys):
    asked = []

    def ask(question, current):
        asked.append(question.id)
        if len(asked) == 1:
            raise RuntimeError("arn:aws:bedrock-agentcore:us-west-2:123456789012:runtime/x refused")
        return {"question": question.id, "session": "s-1", "seconds": 1.0, "points_found": 4,
                "doc": {"usage": {"totalTokens": 10}}, "code": None}
    monkeypatch.setattr(invoke.state, "load", lambda: {"runtimes": {"doc_agent": {}}})
    monkeypatch.setattr(invoke.invoking, "invoke", ask)
    monkeypatch.setattr(sys, "argv", ["invoke.py", "--all"])
    with pytest.raises(SystemExit) as stop:
        invoke.main()
    assert stop.value.code == 1 and len(asked) == len(invoke.QUESTIONS) > 1
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith(f"{asked[0]} FAILED: RuntimeError") and "<ACCOUNT>" in out[0]
    assert len(out) == len(asked)


def test_all_exits_0_when_every_question_answers(monkeypatch):
    record = {"question": "q", "session": "s-1", "seconds": 1.0, "points_found": 4,
              "doc": {"usage": {"totalTokens": 10}}, "code": None}
    monkeypatch.setattr(invoke.state, "load", lambda: {"runtimes": {"doc_agent": {}}})
    monkeypatch.setattr(invoke.invoking, "invoke", lambda question, current: record)
    monkeypatch.setattr(sys, "argv", ["invoke.py", "--all"])
    invoke.main()  # no SystemExit: exit code 0
