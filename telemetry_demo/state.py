"""Local record of what the demo created (git-ignored, mode 0600)."""
import json
import os

from telemetry_demo import config

STATE_PATH = config.REPO / ".demo-state.json"


def load() -> dict:
    if not STATE_PATH.exists():
        return {}
    return json.loads(STATE_PATH.read_text())


def save(state: dict) -> None:
    fd = os.open(STATE_PATH, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(state, f, indent=2, sort_keys=True)
    os.chmod(STATE_PATH, 0o600)


def clear() -> None:
    STATE_PATH.unlink(missing_ok=True)
