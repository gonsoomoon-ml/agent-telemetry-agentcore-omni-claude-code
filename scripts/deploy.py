"""Deploy the two agents to AgentCore Runtime: uv run python scripts/deploy.py [--only code_agent|doc_agent]

Order: bucket, then the code agent (role, Runtime), then the document agent (role with the code agent's ARN, Runtime).
--only deploys that agent again and leaves the other as it is.
"""
import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from telemetry_demo import aws_resources, config, state  # noqa: E402
from telemetry_demo.masking import say  # noqa: E402


def deploy(agent: str, bucket: str, current: dict) -> str:
    code_arn = None
    if agent == "doc_agent":
        found = aws_resources.find_runtime("code_agent")
        if not found:
            raise RuntimeError("deploy the code agent first: its Runtime was not found")
        code_arn = found["agentRuntimeArn"]
    role_arn = aws_resources.ensure_role(agent, code_arn)
    return aws_resources.deploy_runtime(agent, bucket, role_arn, aws_resources.runtime_env(code_arn), current)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", choices=config.AGENTS)
    args = parser.parse_args()
    current = state.load()
    try:
        bucket = aws_resources.ensure_bucket(current)
        for agent in [args.only] if args.only else config.AGENTS:
            deploy(agent, bucket, current)
    except Exception as error:  # a traceback could print an ARN; say() masks the account
        say(f"FAILED: {type(error).__name__}: {error}")
        sys.exit(1)
    say("done")


if __name__ == "__main__":
    main()
