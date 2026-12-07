"""The demo's Omni alert on the code agent's input tokens (no notification channel).

    uv run python scripts/alert.py create [--threshold N]    default config.ALERT_INPUT_TOKENS
    uv run python scripts/alert.py status
    uv run python scripts/alert.py delete                     without a state file: every alert with the demo's name
"""
import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from botocore.exceptions import BotoCoreError, ClientError  # noqa: E402

from telemetry_demo import config, omni, state  # noqa: E402
from telemetry_demo.masking import say  # noqa: E402


def run(command: str, threshold: int) -> None:
    st = state.load()
    if command == "create":
        had = "alert" in st
        alert_id = omni.create_alert(st, threshold)
        state.save(st)
        say(f"alert {alert_id} {'already there' if had else 'created'}: {config.ALERT_NAME}"
            + ("" if had else f", critical above {threshold} input tokens"))
    elif command == "status":
        say(f"alert {st['alert']['id'] if 'alert' in st else '-'}: {omni.alert_state(st)}")
    else:
        had = "alert" in st
        deleted = omni.delete_alert(st)
        if had:
            state.save(st)
        say(f"alert {config.ALERT_NAME} deleted" if deleted else "no alert of the demo found")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["create", "status", "delete"])
    parser.add_argument("--threshold", type=int, default=config.ALERT_INPUT_TOKENS)
    args = parser.parse_args()
    try:
        run(args.command, args.threshold)
    except ClientError as error:  # an Omni message can hold the space ID: the kind and code only
        say(f"FAILED: ClientError {error.response.get('Error', {}).get('Code', '?')}")
        sys.exit(1)
    except BotoCoreError as error:
        say(f"FAILED: {type(error).__name__}")
        sys.exit(1)
    except RuntimeError as error:  # this repo's own messages, which hold no ID
        say(f"FAILED: {error}")
        sys.exit(1)


if __name__ == "__main__":
    main()
