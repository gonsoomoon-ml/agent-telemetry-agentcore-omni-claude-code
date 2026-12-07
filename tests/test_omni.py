import json

import pytest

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
