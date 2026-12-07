# Agent telemetry demo

Two Strands agents on two Amazon Bedrock AgentCore Runtimes: a document agent that calls a code agent.
Their traces are read in CloudWatch Omni; one slow, token-heavy question is found there and fixed here.

## Commands

- Run every script as `uv run python scripts/<name>.py` (deploy, invoke, alert, demo_state, measure).
- Run the tests with `uv run pytest -q`.

## Rules

- The AWS Region is `us-west-2` for every call, Omni included.
- Never write an AWS account number or an ARN in an answer, a table or any output.
  The scripts' output is already masked; keep it that way when you quote it.
- Do not call the AWS CLI (`aws ...`) directly. Use the scripts or the aws-core plugin's tools.
