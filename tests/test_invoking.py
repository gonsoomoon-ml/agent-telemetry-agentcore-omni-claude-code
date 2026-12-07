import json

import sample_repo
from fakes import FakeRuntime
from telemetry_demo.invoking import invoke, points_found
from telemetry_demo.questions import SLOW_TEXT, by_id


def test_points_found():
    answer = "\n".join(f"{f}: {s} - x" for f, s in sample_repo.EXPECTED_POINTS[:3])
    assert points_found(answer) == 3 and points_found("") == 0


def test_invoke_record(monkeypatch):
    body = {"answer": "a", "tool_calls": 2, "usage": {"totalTokens": 5}, "code_agent": {"tool_calls": 9, "usage": {"totalTokens": 7}}}
    fake = FakeRuntime(body=body)
    st = {"runtimes": {"doc_agent": {"arn": "arn:aws:bedrock-agentcore:us-west-2:123456789012:runtime/agenttelemetry_doc_agent-abcdefghij"}}}
    r1, r2 = invoke(by_id("slow"), st, client=fake), invoke(by_id("slow"), st, client=fake)
    assert r1["session"] != r2["session"] and fake.calls[0]["runtimeSessionId"] == r1["session"]
    assert json.loads(fake.calls[0]["payload"]) == {"prompt": SLOW_TEXT}
    assert r1["doc"] == {"tool_calls": 2, "usage": {"totalTokens": 5}} and r1["code"] == {"tool_calls": 9, "usage": {"totalTokens": 7}}
    assert set(r1) == {"question", "session", "seconds", "answer", "doc", "code", "points_found"}
