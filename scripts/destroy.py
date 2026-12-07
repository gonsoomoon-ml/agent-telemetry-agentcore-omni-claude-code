"""Remove everything the demo made, found by name: uv run python scripts/destroy.py"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from telemetry_demo import aws_resources, state  # noqa: E402
from telemetry_demo.masking import say  # noqa: E402


def main() -> None:
    try:
        deleted = aws_resources.destroy(state.load())
    except Exception as error:  # a traceback could print an ARN; say() masks the account
        say(f"FAILED: {type(error).__name__}: {error}")
        sys.exit(1)
    notes = [line for line in deleted if line.startswith(aws_resources.ALERT_NOT_CHECKED)]
    for line in deleted:
        say(line if line in notes else f"deleted {line}")
    say(f"done: {len(deleted) - len(notes)} deleted")


if __name__ == "__main__":
    main()
