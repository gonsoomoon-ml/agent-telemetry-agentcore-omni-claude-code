"""The state a take needs, read from the operator's working copy and from CloudWatch Omni.

  uv run python demo_video/scenes/lib/take_state.py                 prints the state as JSON
  uv run python demo_video/scenes/lib/take_state.py --need '<json>' prints one line per difference; exit 1 when any

The working copy is DEMO_WORKDIR, by default the operator's clone (<out>/operator-pc/home/<repo name>, <out> being
DEMO_VIDEO_OUT or demo_video/out). The state:
  deployed       both agents are in the working copy's .demo-state.json
  code_state     "before" when agents/code_agent/code_tools.py equals demo/before/code_tools.py, else "modified"
  code_version   the code agent's Runtime version from the state file (an int), None when nothing is deployed
  alert          the state file records the demo's Omni alert
  slow_sessions  the slow question's traces in Omni from the last 3 hours, newest first: session, trace_id,
                 trace_seconds (the document agent's root span), tool_calls (every execute_tool span of the trace, the
                 document agent's call of the code agent included), minutes_ago, kind: "before" (the trace holds the
                 code agent's span "invoke_agent code_agent" and 20 or more tool calls), "after" (that span and 8 or
                 fewer), else "partial" (the code agent's spans have not arrived yet, or a count in between)
Wants (--need): deployed, code_state, alert (equal); min_code_version (>=); slow_before_within, slow_after_within
(minutes: the newest slow session of kind "before", or "after", is at most that old).
Exit 0 (printed, or nothing differs), 1 (differences), 2 (a --need that is not a JSON object of known wants, or the
state could not be read: only the error's kind is printed).
Nothing printed holds an account number, an ARN or an Omni space or profile ID. Named take_state, not demo_state:
plan 1's scripts/demo_state.py switches the code agent's file, this only reads.
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
NAME = "agent-telemetry-agentcore-omni-claude-code"
SLOW_PREFIX = "agenttelemetry-slow-"     # config.new_session_id("slow") in telemetry_demo, for the question id "slow"
DOC_SERVICE = "agenttelemetry_doc_agent"  # config.runtime_name("doc_agent"); its service names carry a suffix
HOURS = 3
BEFORE_MIN_CALLS = 20   # plan 1 measured 39 tool calls in the trace before the fix
AFTER_MAX_CALLS = 8     # and 4 after
WANTS = ("deployed", "code_state", "alert", "min_code_version", "slow_before_within", "slow_after_within")


def workdir() -> Path:
    if os.environ.get("DEMO_WORKDIR"):
        return Path(os.environ["DEMO_WORKDIR"])
    out = Path(os.environ.get("DEMO_VIDEO_OUT") or REPO / "demo_video" / "out")
    return out / "operator-pc" / "home" / NAME


def slow_sessions_sql(hours: int = HOURS) -> str:
    """One row per trace of the slow question: its session, start, the root span's seconds and its tool calls."""
    window = f"`@timestamp` BETWEEN NOW() - INTERVAL '{int(hours)} HOUR' AND NOW()"
    return f"""SELECT traceId,
  MAX(attributes['session.id']) AS session,
  MIN(`@timestamp`) AS started,
  MAX(CASE WHEN name = 'POST /invocations' AND resource['attributes']['service.name'] LIKE '{DOC_SERVICE}%'
      THEN CAST(durationNano AS DOUBLE) / 1e9 END) AS seconds,
  SUM(CASE WHEN name LIKE 'execute_tool %' THEN 1 ELSE 0 END) AS tool_calls,
  SUM(CASE WHEN name = 'invoke_agent code_agent' THEN 1 ELSE 0 END) AS code_spans
FROM traces.default
WHERE {window}
  AND traceId IN (SELECT DISTINCT traceId FROM traces.default
                  WHERE {window} AND attributes['session.id'] LIKE '{SLOW_PREFIX}%')
GROUP BY traceId
ORDER BY started DESC
LIMIT 50"""


def _omni_query(sql: str) -> list[dict]:
    sys.path.insert(0, str(REPO))
    from telemetry_demo import omni
    return omni.run_sql(sql)


def _started(value: str) -> datetime:
    """Omni's @timestamp (UTC, no zone: 2026-12-07T17:26:01.222)."""
    t = datetime.fromisoformat(str(value).replace(" ", "T").rstrip("Z"))
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def kind(tool_calls: int, has_code_agent: bool) -> str:
    """"before", "after" or "partial" for one slow trace (see the module's text)."""
    if has_code_agent and tool_calls >= BEFORE_MIN_CALLS:
        return "before"
    if has_code_agent and tool_calls <= AFTER_MAX_CALLS:
        return "after"
    return "partial"


def read_state(work: Path | None = None, query=_omni_query, now: datetime | None = None) -> dict:
    work = Path(work) if work else workdir()
    state_file = work / ".demo-state.json"
    saved = json.loads(state_file.read_text()) if state_file.exists() else {}
    runtimes = saved.get("runtimes", {})
    tools = work / "agents" / "code_agent" / "code_tools.py"
    before = work / "demo" / "before" / "code_tools.py"
    same = tools.exists() and before.exists() and tools.read_bytes() == before.read_bytes()
    version = runtimes.get("code_agent", {}).get("version")
    now = now or datetime.now(timezone.utc)
    sessions = []
    for row in query(slow_sessions_sql()):
        if not row.get("session") or row.get("seconds") in (None, ""):   # the root span has not arrived yet
            continue
        sessions.append({"session": row["session"], "trace_id": row["traceId"],
                         "trace_seconds": round(float(row["seconds"]), 1),
                         "tool_calls": int(float(row.get("tool_calls") or 0)),
                         "minutes_ago": round((now - _started(row["started"])).total_seconds() / 60, 1)})
        sessions[-1]["kind"] = kind(sessions[-1]["tool_calls"], int(float(row.get("code_spans") or 0)) > 0)
    sessions.sort(key=lambda s: s["minutes_ago"])
    return {"deployed": all(agent in runtimes for agent in ("code_agent", "doc_agent")),
            "code_state": "before" if same else "modified",
            "code_version": int(version) if version is not None else None,
            "alert": "alert" in saved,
            "slow_sessions": sessions}


def _shown(value) -> str:
    if value is None:
        return "none"
    return json.dumps(value) if isinstance(value, bool) else str(value)


def _kind(session: dict) -> str:
    """The session's kind; a session written without one (by hand) is classed by its count alone."""
    return session.get("kind") or kind(session["tool_calls"], True)


def _newest(sessions: list[dict], fits) -> dict | None:
    return min((s for s in sessions if fits(s)), key=lambda s: s["minutes_ago"], default=None)


def differences(state: dict, want: dict) -> list[str]:
    """One line per way `state` is not what `want` asks for; [] when the take can go on."""
    unknown = sorted(set(want) - set(WANTS))
    if unknown:
        raise ValueError(f"unknown want: {', '.join(unknown)} (known: {', '.join(WANTS)})")
    lines = []
    for key in ("deployed", "code_state", "alert"):
        if key in want and state[key] != want[key]:
            lines.append(f"{key}: want {_shown(want[key])}, is {_shown(state[key])}")
    if "min_code_version" in want:
        is_ = state["code_version"]
        if is_ is None or is_ < want["min_code_version"]:
            lines.append(f"code_version: want {want['min_code_version']} or more, is {_shown(is_)}")
    for key, what, fits in (
            ("slow_before_within", f"before the fix ({BEFORE_MIN_CALLS} or more tool calls)", lambda s: _kind(s) == "before"),
            ("slow_after_within", f"after the fix ({AFTER_MAX_CALLS} or fewer tool calls)", lambda s: _kind(s) == "after")):
        if key not in want:
            continue
        newest = _newest(state["slow_sessions"], fits)
        if newest is None or newest["minutes_ago"] > want[key]:
            seen = f"{newest['minutes_ago']} minutes ago" if newest else f"none in the last {HOURS} hours"
            lines.append(f"{key}: want a slow run {what} in the last {want[key]} minutes, newest is {seen}")
    return lines


def main(argv=None, query=_omni_query) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--need", help="the wanted state as JSON, e.g. '{\"deployed\": true}'")
    args = parser.parse_args(argv)
    want = None
    if args.need is not None:
        try:
            want = json.loads(args.need)
        except json.JSONDecodeError:
            print("take_state: --need is not JSON")
            return 2
        if not isinstance(want, dict):
            print("take_state: --need is not a JSON object")
            return 2
        unknown = sorted(set(want) - set(WANTS))
        if unknown:   # before any query
            print(f"take_state: unknown want: {', '.join(unknown)} (known: {', '.join(WANTS)})")
            return 2
    try:
        state = read_state(query=query)
    except Exception as error:   # Omni's message may name the account or a user: only the kind is printed
        print(f"take_state: the state could not be read: {type(error).__name__}")
        return 2
    if want is None:
        print(json.dumps(state, indent=2))
        return 0
    lines = differences(state, want)
    for line in lines:
        print(line)
    return 1 if lines else 0


if __name__ == "__main__":
    sys.exit(main())
