"""Switch the code agent between the two demo states: uv run python scripts/demo_state.py before|after|status."""
import argparse
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from telemetry_demo import config  # noqa: E402
from telemetry_demo.masking import say  # noqa: E402

WORKING = config.REPO / "agents/code_agent/code_tools.py"
STATES = {"before": config.REPO / "demo/before/code_tools.py", "after": config.REPO / "demo/fix/code_tools.py"}


def current() -> str:
    """"before" or "after" when the working file equals that copy byte for byte, else "modified"."""
    data = WORKING.read_bytes()
    for name, path in STATES.items():
        if path.exists() and path.read_bytes() == data:
            return name
    return "modified"


def switch(to: str) -> None:
    if not STATES[to].exists():
        raise FileNotFoundError(f"the reference fix is not in this copy: {to} is not available")
    shutil.copyfile(STATES[to], WORKING)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["before", "after", "status"])
    args = parser.parse_args()
    if args.command != "status":
        try:
            switch(args.command)
        except FileNotFoundError as error:
            say(str(error))
            sys.exit(1)
    say(current())


if __name__ == "__main__":
    main()
