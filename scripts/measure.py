"""Measure the slow question with its Omni trace, and compare two measurements.

    uv run python scripts/measure.py run --label <name> [--runs 5]    writes measurements/<name>.json
    uv run python scripts/measure.py compare                          reads measurements/before.json and after.json
"""
import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from telemetry_demo import invoking, omni, state, stats  # noqa: E402
from telemetry_demo.masking import mask, say  # noqa: E402
from telemetry_demo.questions import by_id  # noqa: E402

MEASUREMENTS = REPO / "measurements"
PAUSE_SECONDS = 20
_SHOWN = ("trace_seconds", "total_tokens", "llm_calls", "tool_calls", "code_input_tokens", "runs")


def label(value: str) -> str:
    if not re.fullmatch(r"[a-z0-9-]+", value):
        raise argparse.ArgumentTypeError("use lowercase letters, digits and hyphens")
    return value


def masked(value):
    """`value` with the account masked in every string inside it, before it is serialized: numbers are never
    rewritten, and a trace_id (32 hex characters, not an account number) stays as it is."""
    if isinstance(value, dict):
        return {key: item if key == "trace_id" else masked(item) for key, item in value.items()}
    if isinstance(value, list):
        return [masked(item) for item in value]
    return mask(value) if isinstance(value, str) else value


def measure(name: str, runs: int, current: dict, invoke=invoking.invoke, wait=omni.wait_for_trace,
            pause=time.sleep) -> bool:
    """Send the slow question `runs` times, then wait for each trace. Writes the file only if every trace came.

    The call record only tells when a trace has fully arrived; every number in the file is read from the trace.
    """
    question = by_id("slow")
    records = []
    for n in range(runs):
        if n:
            pause(PAUSE_SECONDS)
        record = invoke(question, current)
        say(f"run {n + 1}/{runs} session={record['session']} seconds={record['seconds']}")
        records.append(record)
    for record in records:
        record["trace"] = wait(record["session"], expect=stats.expected(record))
        say(f"trace {record['session']}: {record['trace']}")
    missing = [r for r in records if r["trace"] is None]
    if missing:
        say(f"no trace for: {'; '.join(f'{r['session']} expect={stats.expected(r)}' for r in missing)}; nothing written")
        return False
    result = {"label": name, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "runs": records, "median": stats.summarize_runs(records)}
    MEASUREMENTS.mkdir(exist_ok=True)
    path = MEASUREMENTS / f"{name}.json"
    path.write_text(json.dumps(masked(result), indent=2, ensure_ascii=False) + "\n")
    say(f"wrote {path.relative_to(REPO)}: {result['median']}")
    return True


def compare() -> bool:
    """Print both medians, the token ratio and the missed targets; True when every target is met."""
    before, after = (json.loads((MEASUREMENTS / f"{n}.json").read_text())["median"] for n in ("before", "after"))
    for key in _SHOWN:
        say(f"{key:<18} before={before.get(key)} after={after.get(key)}")
    ratio = before["total_tokens"] / after["total_tokens"] if after["total_tokens"] else float("inf")
    say(f"token ratio        {ratio:.1f}x")
    missed = stats.missed_targets(before, after)
    for sentence in missed:
        say(f"MISSED: {sentence}")
    if not missed:
        say("all targets met")
    return not missed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    run.add_argument("--label", type=label, required=True)
    run.add_argument("--runs", type=int, default=5)
    commands.add_parser("compare")
    args = parser.parse_args()
    if args.command == "compare":
        sys.exit(0 if compare() else 1)
    current = state.load()
    if "doc_agent" not in current.get("runtimes", {}):
        say("deploy first: the document agent is not in .demo-state.json")
        sys.exit(1)
    kind = omni.query_problem()  # before any paid run: can Omni answer at all?
    if kind:
        say(f"Omni did not answer a test query ({kind}): no question was sent")
        sys.exit(1)
    try:
        written = measure(args.label, args.runs, current)
    except Exception as error:  # a traceback could print an ARN; say() masks the account
        say(f"FAILED: {type(error).__name__}: {error}")
        sys.exit(1)
    sys.exit(0 if written else 1)


if __name__ == "__main__":
    main()
