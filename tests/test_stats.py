import pytest

from telemetry_demo import stats


def test_targets():
    assert stats.missed_targets({"trace_seconds": 47.0, "total_tokens": 90000}, {"trace_seconds": 15.0, "total_tokens": 9000}) == []
    assert len(stats.missed_targets({"trace_seconds": 26.5, "total_tokens": 17196}, {"trace_seconds": 17.0, "total_tokens": 10792})) == 2


def test_median_and_run_summary():
    assert stats.median([3.0, 1.0, 2.0]) == 2.0 and stats.median([1.0, 2.0, 3.0, 4.0]) == 2.5
    runs = [{"trace": {"trace_seconds": t, "total_tokens": k, "llm_calls": 1, "tool_calls": 1}} for t, k in ((40, 9), (50, 7), (45, 8))]
    assert stats.summarize_runs(runs) == {"trace_seconds": 45, "total_tokens": 8, "llm_calls": 1, "tool_calls": 1, "runs": 3}


def test_no_median_from_a_partial_set():
    with pytest.raises(ValueError, match="s-2"):
        stats.summarize_runs([{"session": "s-1", "trace": {"trace_seconds": 40, "total_tokens": 9, "llm_calls": 1, "tool_calls": 1}},
                              {"session": "s-2", "trace": None}])


def test_expected_adds_both_agents():
    record = {"doc": {"tool_calls": 2, "usage": {"inputTokens": 2227, "totalTokens": 3070}},
              "code": {"tool_calls": 22, "usage": {"inputTokens": 166200, "totalTokens": 168037}}}
    assert stats.expected(record) == {"total_tokens": 171107, "tool_calls": 24, "code_input_tokens": 166200}
    assert stats.expected(dict(record, code=None)) == {"total_tokens": 3070, "tool_calls": 2, "code_input_tokens": 0}


def test_expected_has_the_code_agent_input_tokens():
    record = {"doc": {"tool_calls": 2, "usage": {"inputTokens": 2227, "totalTokens": 3070}},
              "code": {"tool_calls": 22, "usage": {"inputTokens": 166200, "totalTokens": 168037}}}
    assert stats.expected(record)["code_input_tokens"] == 166200
    assert stats.expected(dict(record, code=None))["code_input_tokens"] == 0
