"""Names, region and model shared by every local script. Never runs inside a Runtime."""
import os
import random
import string
from datetime import datetime, timezone
from pathlib import Path

import boto3

PREFIX = "agenttelemetry"
REGION = os.environ.get("DEMO_REGION") or "us-west-2"  # empty counts as unset
MODEL_ID = os.environ.get("DEMO_MODEL_ID") or "us.anthropic.claude-sonnet-5-5"
ENVIRONMENT = "demo"
AGENTS = ("code_agent", "doc_agent")  # deploy order
REPO = Path(__file__).resolve().parent.parent
BUCKET_PREFIX = "agenttelemetry-code-"
ALERT_NAME = "agenttelemetry-code-agent-input-tokens"
# Kept at 20,000 after the measurement: the design document allows any value between twice the after median
# and half the before median of the code agent's input tokens.
ALERT_INPUT_TOKENS = 20000

_account_id: str | None = None


def runtime_name(agent: str) -> str:
    return f"{PREFIX}_{agent}"


def role_name(agent: str) -> str:
    return f"{PREFIX}-{agent.replace('_', '-')}"


def log_group_prefix(agent: str) -> str:
    return f"/aws/bedrock-agentcore/runtimes/{runtime_name(agent)}-"


def session() -> boto3.Session:
    return boto3.Session(region_name=REGION)


def account_id() -> str:
    """Account number from STS, cached. Used for ARNs only, never printed."""
    global _account_id
    if _account_id is None:
        _account_id = session().client("sts").get_caller_identity()["Account"]
    return _account_id


def new_session_id(label: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    suffix = "".join(random.choices(string.ascii_lowercase, k=12))
    return f"{PREFIX}-{label}-{stamp}-{suffix}"
