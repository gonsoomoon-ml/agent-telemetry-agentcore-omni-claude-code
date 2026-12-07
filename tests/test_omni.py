import json

import pytest
from botocore.exceptions import ClientError

from telemetry_demo import config, omni

REPO = config.REPO
ROWS = json.loads((REPO / "tests/data/spike_slow_trace.json").read_text())


def test_summarize_matches_what_omni_showed():
    s = omni.summarize(ROWS)
    assert s["trace_seconds"] == pytest.approx(26.475) and s["spans"] == 37
    assert (s["input_tokens"], s["output_tokens"], s["total_tokens"]) == (14520, 2676, 17196)
    assert s["code_input_tokens"] == 12019
    assert (s["llm_calls"], s["tool_calls"]) == (7, 11)


def test_summarize_waits_for_the_root_span():
    assert omni.summarize([]) is None
    assert omni.summarize([r for r in ROWS if not r["service"].startswith("agenttelemetry_doc_agent")]) is None


def test_sql_has_a_time_window_and_refuses_odd_session_ids():
    sql = omni.session_spans_sql("agenttelemetry-slow-20261207-110104-abcdefghijkl")
    assert sql.count("`@timestamp` BETWEEN NOW() - INTERVAL '6 HOUR' AND NOW()") == 2
    assert "attributes['session.id'] = 'agenttelemetry-slow-20261207-110104-abcdefghijkl'" in sql
    with pytest.raises(ValueError):
        omni.session_spans_sql("x' OR '1'='1")


def test_wait_returns_when_the_span_count_is_stable(monkeypatch):
    monkeypatch.setattr(omni.time, "sleep", lambda seconds: None)
    answers = iter([[], ROWS[:20], ROWS, ROWS])
    assert omni.wait_for_trace("s-1", query=lambda sql: next(answers))["spans"] == 37


def test_wait_gives_up(monkeypatch):
    clock = [0.0]
    monkeypatch.setattr(omni.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(omni.time, "sleep", lambda seconds: clock.__setitem__(0, clock[0] + seconds))
    assert omni.wait_for_trace("s-1", timeout=60, every=30, query=lambda sql: []) is None


class FakeOmni:
    def __init__(self, statuses, pages=None, fail_on_start=False):
        self.statuses, self.pages, self.fail_on_start = list(statuses), pages or {None: {"rows": []}}, fail_on_start
        self.calls = []

    def start_telemetry_query_session(self, **kw):
        self.calls.append(("start_session", kw))
        return {"sessionId": "sess-abcdefghij"}

    def start_telemetry_query(self, **kw):
        self.calls.append(("start_query", kw))
        if self.fail_on_start:
            raise RuntimeError("boom")
        return {"queryId": "q-abcdefghij", "sessionId": kw["sessionId"]}

    def get_telemetry_query_results(self, **kw):
        self.calls.append(("get", kw))
        status = self.statuses.pop(0) if self.statuses else "Complete"
        return {"status": status, **self.pages[kw.get("nextToken")]}

    def stop_telemetry_query_session(self, **kw):
        self.calls.append(("stop_session", kw))


def test_run_sql_polls_pages_and_stops_the_session(monkeypatch):
    monkeypatch.setattr(omni.time, "sleep", lambda seconds: None)
    fake = FakeOmni(["Running", "Complete"],
                    {None: {"rows": [{"a": 1}], "nextToken": "t2"}, "t2": {"rows": [{"a": 2}]}})
    assert omni.run_sql("SELECT 1", omni=fake) == [{"a": 1}, {"a": 2}]
    assert fake.calls[0] == ("start_session", {"sessionName": config.PREFIX})
    assert fake.calls[1] == ("start_query", {"sessionId": "sess-abcdefghij", "queryString": "SELECT 1"})
    assert ("get", {"queryId": "q-abcdefghij", "nextToken": "t2"}) in fake.calls
    assert fake.calls[-1] == ("stop_session", {"sessionId": "sess-abcdefghij"})


@pytest.mark.parametrize("fake", [FakeOmni(["Failed"]), FakeOmni([], fail_on_start=True)])
def test_run_sql_stops_the_session_on_an_error(monkeypatch, fake):
    monkeypatch.setattr(omni.time, "sleep", lambda seconds: None)
    with pytest.raises(RuntimeError):
        omni.run_sql("SELECT 1", omni=fake)
    assert fake.calls[-1] == ("stop_session", {"sessionId": "sess-abcdefghij"})


FULL = {"total_tokens": 17196, "tool_calls": 11, "code_input_tokens": 12019}


def test_wait_with_expect_skips_a_stable_but_short_trace(monkeypatch):
    monkeypatch.setattr(omni.time, "sleep", lambda seconds: None)
    short = [dict(r, in_tok=None) if r["name"] == "chat us.anthropic.claude-sonnet-5-5" and r["in_tok"] == "4695" else r
             for r in ROWS]  # same 37 spans, one model call's tokens not arrived yet
    assert len(short) == 37 and omni.summarize(short)["total_tokens"] < FULL["total_tokens"]
    answers = iter([short, short, short, ROWS])
    s = omni.wait_for_trace("s-1", query=lambda sql: next(answers), expect=FULL)
    assert (s["total_tokens"], s["tool_calls"], s["spans"]) == (17196, 11, 37)


def test_wait_with_expect_gives_up_when_the_trace_never_matches(monkeypatch):
    clock = [0.0]
    monkeypatch.setattr(omni.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(omni.time, "sleep", lambda seconds: clock.__setitem__(0, clock[0] + seconds))
    expect = dict(FULL, tool_calls=12)
    assert omni.wait_for_trace("s-1", timeout=120, every=30, query=lambda sql: ROWS, expect=expect) is None


CODE_SPAN = "invoke_agent code_agent"


def test_summarize_adds_up_every_code_agent_span():
    second = dict(next(r for r in ROWS if r["name"] == CODE_SPAN), in_tok="1000")
    assert omni.summarize(ROWS + [second])["code_input_tokens"] == 13019


def test_wait_with_expect_waits_for_the_code_agent_span(monkeypatch):
    monkeypatch.setattr(omni.time, "sleep", lambda seconds: None)
    no_code_span = [dict(r, name="execute_event_loop_cycle", in_tok=None, out_tok=None) if r["name"] == CODE_SPAN else r
                    for r in ROWS]  # same 37 spans and totals, but invoke_agent code_agent not arrived yet
    assert omni.summarize(no_code_span)["total_tokens"] == 17196 and omni.summarize(no_code_span)["code_input_tokens"] == 0
    answers = iter([no_code_span, no_code_span, no_code_span, ROWS])
    assert omni.wait_for_trace("s-1", query=lambda sql: next(answers), expect=FULL)["code_input_tokens"] == 12019


class StuckOmni(FakeOmni):
    def get_telemetry_query_results(self, **kw):
        self.calls.append(("get", kw))
        return {"status": "Running"}


def test_run_sql_gives_up_on_a_stuck_query(monkeypatch):
    clock = [0.0]
    monkeypatch.setattr(omni.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(omni.time, "sleep", lambda seconds: clock.__setitem__(0, clock[0] + seconds))
    fake = StuckOmni([])
    with pytest.raises(RuntimeError):
        omni.run_sql("SELECT 1", omni=fake)
    assert omni.QUERY_TIMEOUT_SECONDS == 120 and clock[0] <= 121
    assert fake.calls[-1] == ("stop_session", {"sessionId": "sess-abcdefghij"})


def _throttled():
    from botocore.exceptions import ClientError
    return ClientError({"Error": {"Code": "ThrottlingException", "Message": "secret detail 123456789012"}}, "GetTelemetryQueryResults")


@pytest.mark.parametrize("error", [RuntimeError("Omni query ended with status Failed"), _throttled()])
def test_wait_survives_a_failed_poll(monkeypatch, capsys, error):
    monkeypatch.setattr(omni.time, "sleep", lambda seconds: None)
    answers = iter([error, ROWS, ROWS])

    def query(sql):
        answer = next(answers)
        if isinstance(answer, Exception):
            raise answer
        return answer
    assert omni.wait_for_trace("s-1", query=query)["spans"] == 37
    out = capsys.readouterr().out
    assert type(error).__name__ in out and "secret detail" not in out and "status Failed" not in out
    assert ("ThrottlingException" in out) == (type(error).__name__ == "ClientError")


def test_wait_gives_up_when_every_poll_fails(monkeypatch):
    clock = [0.0]
    monkeypatch.setattr(omni.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(omni.time, "sleep", lambda seconds: clock.__setitem__(0, clock[0] + seconds))

    def query(sql):
        raise _throttled()
    assert omni.wait_for_trace("s-1", timeout=120, every=30, query=query) is None


def test_wait_does_not_hide_a_bad_session_id():
    with pytest.raises(ValueError):
        omni.wait_for_trace("x' OR '1'='1", query=lambda sql: ROWS)


def test_query_problem_is_none_when_omni_answers():
    sent = []
    assert omni.query_problem(query=lambda sql: sent.append(sql) or []) is None
    assert len(sent) == 1 and "agenttelemetry-check" in sent[0]


@pytest.mark.parametrize("error, kind", [
    (ClientError({"Error": {"Code": "AccessDeniedException", "Message": "user 123456789012 in space-1"}},
                 "StartTelemetryQuerySession"), "ClientError AccessDeniedException"),
    (RuntimeError("Omni query ended with status Failed in space-1"), "RuntimeError")])
def test_query_problem_names_only_the_kind(error, kind):
    def query(sql):
        raise error
    assert omni.query_problem(query=query) == kind
