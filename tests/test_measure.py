import json
import sys

from telemetry_demo import config

sys.path.insert(0, str(config.REPO / "scripts"))
import measure  # noqa: E402

TRACE = {"trace_seconds": 30.0, "total_tokens": 9, "llm_calls": 1, "tool_calls": 1, "code_input_tokens": 5}


def fake_invoke():
    sessions = iter([("s-1", 100), ("s-2", 200)])

    def invoke(question, current):
        assert question.id == "slow"
        session, code_tokens = next(sessions)
        return {"question": "slow", "session": session, "seconds": 30.0,
                "answer": "arn:aws:bedrock-agentcore:us-west-2:123456789012:runtime/x",
                "doc": {"tool_calls": 2, "usage": {"totalTokens": 10}},
                "code": {"tool_calls": 3, "usage": {"inputTokens": code_tokens - 1, "totalTokens": code_tokens}}}
    return invoke


def test_run_writes_a_masked_file(tmp_path, monkeypatch):
    monkeypatch.setattr(measure, "MEASUREMENTS", tmp_path)
    monkeypatch.setattr(measure, "REPO", tmp_path.parent)
    pauses, waits = [], []

    def wait(session, expect):
        waits.append((session, expect))
        return dict(TRACE)
    assert measure.measure("check", 2, {}, invoke=fake_invoke(), wait=wait, pause=pauses.append)
    assert waits == [("s-1", {"total_tokens": 110, "tool_calls": 5, "code_input_tokens": 99}),
                     ("s-2", {"total_tokens": 210, "tool_calls": 5, "code_input_tokens": 199})]
    text = (tmp_path / "check.json").read_text()
    assert "123456789012" not in text and "<ACCOUNT>" in text
    data = json.loads(text)
    assert data["label"] == "check" and pauses == [20]
    assert [r["session"] for r in data["runs"]] == ["s-1", "s-2"] and data["median"]["runs"] == 2


def test_run_writes_nothing_when_a_trace_is_missing(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(measure, "MEASUREMENTS", tmp_path)
    wait = lambda s, expect: dict(TRACE) if s == "s-1" else None  # noqa: E731
    assert not measure.measure("check", 2, {}, invoke=fake_invoke(), wait=wait, pause=lambda s: None)
    missing = [line for line in capsys.readouterr().out.splitlines() if line.startswith("no trace")]
    assert list(tmp_path.iterdir()) == [] and len(missing) == 1
    assert "s-2" in missing[0] and "'total_tokens': 210" in missing[0] and "'tool_calls': 5" in missing[0]
    assert "'code_input_tokens': 199" in missing[0]
    assert "s-1" not in missing[0]


def test_main_sends_no_question_when_omni_does_not_answer(monkeypatch, capsys):
    import pytest

    def must_not_run(*args, **kwargs):
        pytest.fail("a question was sent")
    monkeypatch.setattr(measure.state, "load", lambda: {"runtimes": {"doc_agent": {}}})
    monkeypatch.setattr(measure.omni, "query_problem", lambda: "ClientError AccessDeniedException")
    monkeypatch.setattr(measure, "measure", must_not_run)
    monkeypatch.setattr(sys, "argv", ["measure.py", "run", "--label", "check", "--runs", "1"])
    with pytest.raises(SystemExit) as stop:
        measure.main()
    assert stop.value.code == 1
    assert capsys.readouterr().out == ("Omni did not answer a test query (ClientError AccessDeniedException): "
                                       "no question was sent\n")


def test_run_masks_strings_only_and_keeps_numbers_and_trace_ids(tmp_path, monkeypatch):
    monkeypatch.setattr(measure, "MEASUREMENTS", tmp_path)
    monkeypatch.setattr(measure, "REPO", tmp_path.parent)
    trace_id = "abcdef123456789012abcdefabcdef12"          # 32 hex characters with 12 digits in a row
    trace = {**TRACE, "trace_seconds": 47.123456789012, "trace_id": trace_id}   # exactly 12 decimals
    assert measure.measure("check", 1, {}, invoke=fake_invoke(), wait=lambda s, expect: dict(trace),
                           pause=lambda s: None)
    data = json.loads((tmp_path / "check.json").read_text())
    run = data["runs"][0]
    assert run["trace"]["trace_seconds"] == 47.123456789012 and run["trace"]["trace_id"] == trace_id
    assert run["answer"] == "arn:aws:bedrock-agentcore:us-west-2:<ACCOUNT>:runtime/x"
