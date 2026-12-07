import json

import doc_tools
from fakes import FakeRuntime
from spec_docs import SPEC

ARN = "arn:aws:bedrock-agentcore:us-west-2:123456789012:runtime/agenttelemetry_code_agent-abcdefghij"


def test_spec_shape():
    assert 6 <= len(SPEC) <= 8 and "retransmission timer" in SPEC
    assert all(k == k.lower() and v.startswith("SYNTHETIC-STD") for k, v in SPEC.items())


def test_lookup_hit_and_miss():
    assert doc_tools.lookup_spec(topic="Retransmission Timer").startswith("SYNTHETIC-STD")
    miss = doc_tools.lookup_spec(topic="zzz")
    assert miss.startswith("no such topic") and "retransmission timer" in miss


def test_ask_passes_the_session_and_the_question(monkeypatch):
    monkeypatch.setenv("CODE_AGENT_ARN", ARN)
    fake, seen = FakeRuntime(body={"answer": "mac/x.c: f - starts", "tool_calls": 2, "usage": {"totalTokens": 9}}), {}
    ask = doc_tools.make_ask_code_agent("s" * 40, seen, client=fake)
    assert ask("where?") == "mac/x.c: f - starts"
    call = fake.calls[0]
    assert call["agentRuntimeArn"] == ARN and call["runtimeSessionId"] == "s" * 40
    assert json.loads(call["payload"]) == {"prompt": "where?"}
    assert seen["code_agent"] == {"tool_calls": 2, "usage": {"totalTokens": 9}}


def test_ask_failure_does_not_leak_the_arn(monkeypatch):
    monkeypatch.setenv("CODE_AGENT_ARN", ARN)
    ask = doc_tools.make_ask_code_agent("s" * 40, {}, client=FakeRuntime(error=RuntimeError(f"throttled on {ARN}")))
    assert ask("where?") == "ERROR: the code agent call failed (RuntimeError)"


def test_two_code_agent_calls_add_up(monkeypatch):
    monkeypatch.setenv("CODE_AGENT_ARN", ARN)
    usage = {"inputTokens": 7, "outputTokens": 2, "totalTokens": 9}
    fake, seen = FakeRuntime(body={"answer": "a", "tool_calls": 2, "usage": usage}), {}
    ask = doc_tools.make_ask_code_agent("s" * 40, seen, client=fake)
    ask("first?")
    ask("second?")
    assert len(fake.calls) == 2
    assert seen["code_agent"] == {"tool_calls": 4, "usage": {"inputTokens": 14, "outputTokens": 4, "totalTokens": 18}}


def test_prompt_keeps_the_answer_short():
    assert "at most 6 lines in total" in doc_tools.SYSTEM_PROMPT and "without headings" in doc_tools.SYSTEM_PROMPT
