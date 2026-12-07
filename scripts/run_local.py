"""Run an agent on this machine against the real model: uv run python scripts/run_local.py code "<prompt>"."""
import argparse
import importlib
import os
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from telemetry_demo import config  # noqa: E402
from telemetry_demo.masking import say  # noqa: E402

AGENTS = {"code": "code_agent"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("agent", choices=sorted(AGENTS))
    parser.add_argument("prompt")
    args = parser.parse_args()
    os.environ["MODEL_ID"] = os.environ.get("MODEL_ID") or config.MODEL_ID
    os.environ["DEMO_REGION"] = config.REGION  # config already treats an empty value as unset
    name = AGENTS[args.agent]
    sys.path.insert(0, str(REPO / "agents" / name))
    module = importlib.import_module(name)
    start = time.monotonic()
    result = module.run(args.prompt)
    say(f"seconds: {time.monotonic() - start:.1f}")
    say(f"tool_calls: {result['tool_calls']}")
    say(f"usage: {result['usage']}")
    say(result["answer"])


if __name__ == "__main__":
    main()
