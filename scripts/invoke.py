"""Send questions to the deployed document agent: uv run python scripts/invoke.py --id <id> | --all

Prints one line per question: id, session, seconds, doc tokens, code tool calls, code tokens, points_found.
"""
import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from telemetry_demo import invoking, state  # noqa: E402
from telemetry_demo.masking import say  # noqa: E402
from telemetry_demo.questions import QUESTIONS, by_id  # noqa: E402


def line(record: dict) -> str:
    code = record["code"]
    code_part = (f"code_tool_calls={code['tool_calls']} code_tokens={code['usage'].get('totalTokens')}"
                 if code else "code_tool_calls=- code_tokens=-")
    return (f"{record['question']} session={record['session']} seconds={record['seconds']} "
            f"doc_tokens={record['doc']['usage'].get('totalTokens')} {code_part} points_found={record['points_found']}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--id", choices=[q.id for q in QUESTIONS])
    group.add_argument("--all", action="store_true")
    args = parser.parse_args()
    current = state.load()
    if "doc_agent" not in current.get("runtimes", {}):
        say("deploy first: the document agent is not in .demo-state.json")
        sys.exit(1)
    failed = 0
    for question in QUESTIONS if args.all else [by_id(args.id)]:
        try:
            record = invoking.invoke(question, current)
        except Exception as error:  # a traceback could print an ARN; say() masks the account
            say(f"{question.id} FAILED: {type(error).__name__}: {error}")
            failed += 1
            continue
        say(line(record))
    if failed:  # a shell chain or an agent reads the exit code
        sys.exit(1)


if __name__ == "__main__":
    main()
