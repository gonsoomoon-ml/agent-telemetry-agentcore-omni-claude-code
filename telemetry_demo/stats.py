"""Medians of measured runs and the demo's before/after targets."""
BEFORE_MIN_SECONDS, AFTER_MAX_SECONDS, MIN_TOKEN_RATIO = 45.0, 20.0, 4.0

_KEYS = ("trace_seconds", "total_tokens", "llm_calls", "tool_calls", "code_input_tokens")


def median(values: list[float]) -> float:
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


def expected(record: dict) -> dict:
    """What a complete trace must show, from a call record: both agents' tokens and tool calls added up,
    and the code agent's input tokens."""
    code = record.get("code")
    agents = [record["doc"]] + ([code] if code else [])
    return {"total_tokens": sum(a["usage"]["totalTokens"] for a in agents),
            "tool_calls": sum(a["tool_calls"] for a in agents),
            "code_input_tokens": code["usage"]["inputTokens"] if code else 0}


def summarize_runs(runs: list[dict]) -> dict:
    """Medians over runs that all have a trace; refuses a partial set."""
    missing = [run.get("session", "?") for run in runs if run.get("trace") is None]
    if missing:
        raise ValueError(f"no trace for session(s): {', '.join(missing)}")
    traces = [run["trace"] for run in runs]
    summary = {key: median([t[key] for t in traces]) for key in _KEYS if all(key in t for t in traces)}
    summary["runs"] = len(runs)
    return summary


def missed_targets(before: dict, after: dict) -> list[str]:
    missed = []
    if before["trace_seconds"] < BEFORE_MIN_SECONDS:
        missed.append(f"before takes {before['trace_seconds']:.1f} s, under the {BEFORE_MIN_SECONDS:.0f} s target.")
    if after["trace_seconds"] > AFTER_MAX_SECONDS:
        missed.append(f"after takes {after['trace_seconds']:.1f} s, over the {AFTER_MAX_SECONDS:.0f} s target.")
    ratio = before["total_tokens"] / after["total_tokens"] if after["total_tokens"] else float("inf")
    if ratio < MIN_TOKEN_RATIO:
        missed.append(f"before uses {ratio:.1f}x the tokens of after, under the {MIN_TOKEN_RATIO:.0f}x target.")
    return missed
