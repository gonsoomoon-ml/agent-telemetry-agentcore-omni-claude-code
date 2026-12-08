# Agent Telemetry

**Deploy on AgentCore Runtime, find with CloudWatch Omni, fix with Claude Code**

<!-- links:start -->
[한국어](README.md) | English | Web deck: the link in this repo's About | [Video (YouTube)](https://youtu.be/ybavH_hyQBE)
<!-- links:end -->

A demo of agent telemetry with Amazon Bedrock AgentCore and CloudWatch Omni.

## What it shows

- Two agents run on Amazon Bedrock AgentCore Runtime (a managed AWS environment that runs the agent code you upload). The document agent takes the question and asks the code agent where the answer is implemented.
- On Runtime, every run is recorded in CloudWatch automatically. The full record of one request is a trace; one step inside it (one model call, one tool call) is a span.
- One question gets a correct answer but is slow and uses many tokens (the units of text a model reads and writes). You find it in CloudWatch Omni (the CloudWatch capability that queries and compares traces and spans and sets alerts on them).
- Claude Code finds the cause in Omni, fixes the code, deploys it again, and creates an alert that fires if the same problem comes back.

All sample data is invented. The standard document (`agents/doc_agent/spec_docs.py`) and the in-house code (the C source in `agents/code_agent/sample_repo/`) were written for this demo; they are not a real standard or any company's code.

<!-- video:start -->
[![Demo video](demo_video/poster.png)](https://youtu.be/ybavH_hyQBE)
https://youtu.be/ybavH_hyQBE
<!-- video:end -->

The video was made with the method in [demo_video/](demo_video/README.md). It also plays on slide 3 of the web deck, whose link is in this repo's About.

## Results

The slow question was run 5 times before the fix and 5 times after it, each in a new session. The numbers are the medians read from the traces in Omni (2026-12-07, `us-west-2`). The raw data is in `measurements/before.json` and `measurements/after.json`. Your own runs will give different numbers.

| | Before the fix | After the fix |
|---|---|---|
| Trace duration | 47.1 s | 12.6 s |
| Total tokens | 780,422 | 8,261 |
| Model calls | 39 | 5 |
| Tool calls | 39 | 4 |
| Code agent input tokens | 774,079 | 4,429 |

Total tokens differ by a factor of 94.5. Before the fix, the code agent reads files one at a time (`read_file`). Every file it reads stays in the conversation, so each model call has more input tokens than the one before. After the fix, it searches all files in one call (`search_code`). The call chain in the sample code (36 files, 84–90 lines each) was sized on purpose to show the cost of reading one file at a time. With other code, the size of the difference changes.

## Architecture

![Architecture of the demo](demo_video/assets/architecture-en.png)

1. A user (an engineer) sends a design question to the document agent, which looks up the standard document.
2. The document agent calls the code agent, which reads the in-house code files and returns where the answer is implemented.
3. Both agents call the model (Claude Sonnet 5.5) on Amazon Bedrock.
4. Both Runtimes send their spans to CloudWatch (built-in instrumentation). There, two screens serve the operator: GenAI Observability in the CloudWatch console, where the operator notices which agent uses the most tokens and costs the most, and CloudWatch Omni, where the operator traces, compares and sets alerts.
5. The developer asks Claude Code, with the Omni skills of the aws-core plugin, for the cause. Claude Code queries the spans in Omni and creates the alert.
6. Claude Code fixes the code agent and deploys the fix.

## Prerequisites

- An AWS account and local AWS credentials. The Region is `us-west-2`.
- Access to Claude Sonnet 5.5 (`us.anthropic.claude-sonnet-5-5`) in Amazon Bedrock.
- [uv](https://docs.astral.sh/uv/) (a tool that manages Python packages and virtual environments).
- CloudWatch Transaction Search must be turned on ([how to turn it on](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/observability-configure.html)). If it is off, spans do not reach Omni and no measurement file is written. This demo does not change this setting.
- One CloudWatch Omni space. The demo does not create a space; it uses one that already exists.
- The credentials that run the scripts need permission to call the APIs below. The list was taken from the code (`telemetry_demo/`) as what `scripts/deploy.py`, `destroy.py`, `alert.py`, `invoke.py` and `measure.py` call; it has not been tried as a policy.
  - Amazon S3: `s3:ListAllMyBuckets`, `s3:CreateBucket`, `s3:PutObject`, `s3:ListBucket`, `s3:DeleteObject`, `s3:DeleteBucket`
  - IAM: `iam:GetRole`, `iam:CreateRole`, `iam:PutRolePolicy`, `iam:PassRole` (the execution role is passed to Runtime), `iam:DeleteRolePolicy`, `iam:DeleteRole`
  - AgentCore: `bedrock-agentcore:ListAgentRuntimes`, `bedrock-agentcore:CreateAgentRuntime`, `bedrock-agentcore:GetAgentRuntime`, `bedrock-agentcore:UpdateAgentRuntime`, `bedrock-agentcore:DeleteAgentRuntime`, `bedrock-agentcore:InvokeAgentRuntime`
  - CloudWatch Logs: `logs:DescribeLogGroups`, `logs:DeleteLogGroup`
  - CloudWatch Omni (boto3 client `cloudwatchomni`; the IAM action names were not checked, so these are the API names): `StartTelemetryQuerySession`, `StartTelemetryQuery`, `GetTelemetryQueryResults`, `StopTelemetryQuerySession`, `ListSpaces`, `ListAccessProfiles`, `CreateAlert`, `GetAlert`, `ListAlerts`, `DeleteAlert`
  - AWS STS: `GetCallerIdentity` (reads the account number)

Settings are passed as environment variables. Copy `.env.example` to `.env`, fill it in, and load it into your shell. `.env` is not committed to git.

```bash
cp .env.example .env    # fill in the values you need
set -a; source .env; set +a
```

- `DEMO_REGION`, `DEMO_MODEL_ID`: left empty, the defaults `us-west-2` and `us.anthropic.claude-sonnet-5-5` are used. Other values have not been tried.
- `OMNI_SPACE_ID`, `OMNI_PROFILE_ID`: the ID of the space where the alert is created, and the ID of its access profile `DefaultAccessProfileForAsyncWorkflows`. If the account has only one space, you can leave them empty and the script finds them.

## Try it locally first

This runs the code agent on your computer against the real model. It creates nothing in AWS, but the model calls cost money. The demo's questions, the agents' prompts and the sample documents are in Korean, so the question below is kept as it is, and the agent answers in Korean.

```bash
uv sync
# "In our code, which constant sets the default number of HARQ processes in config/harq_params.h?"
uv run python scripts/run_local.py code "우리 코드의 config/harq_params.h에서 HARQ 프로세스 수의 기본값은 어떤 상수로 정해져 있습니까?"
```

## Command order

Run every script from the top of the repo as `uv run python scripts/<name>.py`. Account numbers are masked in the output. Information about the resources created is saved in `.demo-state.json` (not committed to git).

```bash
uv sync                                                    # installs the dependencies
uv run python scripts/deploy.py                            # creates the bucket, 2 execution roles and 2 Runtimes
uv run python scripts/invoke.py --all                      # sends the 9 questions one by one, each in a new session
uv run python scripts/measure.py run --label before        # sends the slow question 5 times and writes measurements/before.json
uv run python scripts/demo_state.py after                  # switches the code agent's tool to the fixed version
uv run python scripts/deploy.py --only code_agent          # deploys only the code agent again
uv run python scripts/measure.py run --label after         # writes measurements/after.json
uv run python scripts/measure.py compare                   # prints the two medians and the token ratio
uv run python scripts/alert.py create                      # creates the alert on the code agent's input tokens (threshold 20,000)
uv run python scripts/alert.py status                      # prints the alert state (OK or CRITICAL)
uv run python scripts/destroy.py                           # deletes everything the demo created
```

- Each Runtime takes a few minutes to become ready. Traces take a few minutes after a run to fully arrive in Omni. Before sending questions, `measure.py run` sends one test query to Omni and stops if it fails. After that, it waits up to 15 minutes for the trace of each run. If any run does not fully arrive, it writes no file and prints that session.
- The first time, measure only once with `uv run python scripts/measure.py run --label check --runs 1` to check that traces reach Omni. The default of 5 runs costs about $8 before the fix.
- `measure.py run` overwrites the measurement files in the repo. To keep them under another name, give `--label` another name (`compare` reads `before` and `after`).
- `scripts/demo_state.py before` puts the code back to its state before the fix, and `scripts/demo_state.py status` prints the current state.
- `scripts/alert.py delete` deletes only the alert. `destroy.py` deletes the alert too.
- `scripts/destroy.py` deletes without asking. It finds resources by name (Runtimes `agenttelemetry_*`, roles `agenttelemetry-*-agent`, buckets `agenttelemetry-code-*`, the Runtimes' log groups, the alert `agenttelemetry-code-agent-input-tokens`), so it also deletes a copy of this demo that someone else deployed in the same account. Deploy only one copy of this demo per account. It does not delete the web deck published with `deck/publish.sh`; how to delete the deck is in [deck/README.md](deck/README.md).
- If Claude Code created an alert with another name through the plugin's tools, `destroy.py` does not delete it. Delete it in Omni yourself. Trace data stays in CloudWatch.
- The alert has no notification channel. Only its state changes.
- `scripts/set_links.py` is for whoever publishes this repo. It writes the YouTube address into this README, the Korean README and the deck, and the repo address into the deck only (both addresses are also kept in `links.json`). The deck's own address is not written to the repo's files; it is in this repo's About.

## What `deploy` creates

These resources are created in `us-west-2`. Their names are set in `telemetry_demo/config.py`.

| Resource | Name | Count |
|---|---|---|
| S3 bucket (code packages) | `agenttelemetry-code-` + 10 random characters | 1 |
| IAM execution role | `agenttelemetry-code-agent`, `agenttelemetry-doc-agent` | 2 |
| AgentCore Runtime | `agenttelemetry_code_agent`, `agenttelemetry_doc_agent` | 2 |
| CloudWatch log group (created by the Runtime when it writes logs) | starts with `/aws/bedrock-agentcore/runtimes/agenttelemetry_code_agent-` or `/aws/bedrock-agentcore/runtimes/agenttelemetry_doc_agent-` | one per Runtime |
| CloudWatch Omni alert (created by `alert.py create`) | `agenttelemetry-code-agent-input-tokens` | 1 |

`destroy` deletes all of them. Of the two execution roles, only the document agent's role is allowed to invoke the code agent's Runtime.

## Follow along with Claude Code

Run `deploy.py` and `invoke.py --all` in the state before the fix, then open Claude Code at the top of the repo. The repo's `CLAUDE.md` tells Claude Code the Region and the output rules.

1. Install the `aws-core` plugin of Agent Toolkit for AWS. It provides the skill `aws-core:aws-observability`, which queries Omni, and an MCP server. The MCP server runs with `uvx` and signs requests with your local AWS credentials. If you see a message that the marketplace cannot be found, first run `/plugin marketplace add anthropics/claude-plugins-official`.

   ```
   /plugin install aws-core@claude-plugins-official
   /reload-plugins
   ```

2. Paste the 3 prompts in `prompts/` into one conversation, in order. The prompts are written in Korean; Claude Code understands them as they are.
   - `prompts/1-find-cause.md`: finds the slowest trace of the last hour, puts the time of each span in a table, and explains why it is slow.
   - `prompts/2-fix-and-redeploy.md`: fixes the code agent's tool to search all files in one call, makes the tests pass, and deploys again. In the rehearsal, Claude Code ran `scripts/deploy.py --only code_agent`.
   - `prompts/3-create-alert.md`: creates an alert that fires when the code agent's input tokens go over 20,000. In the rehearsal, Claude Code created the alert with `scripts/alert.py create`, not with the plugin.
3. Claude Code asks for permission before it runs a command. Read the command, then allow it.

The answers differ a little on every run. `demo/fix/` is a reference answer for those who follow along without Claude Code. `scripts/demo_state.py after` copies it to the working file (`agents/code_agent/code_tools.py`). `demo/before/` is the original before the fix.

After Claude Code has made the fix, check it with `REQUIRE_FIX=1 uv run pytest -q`. With this variable set, the search tests fail instead of being skipped when the working file has no `search_code`.

## Tests

```bash
uv run pytest -q    # tests that do not call AWS
```

## Cost

Calculated with the Anthropic API list price of Claude Sonnet 5.5: $2 per million input tokens and $10 per million output tokens (as of 2026-12-07). The input and output tokens are the medians of the 5 measured runs.

| | Input tokens | Output tokens | Model cost of one run (estimate) |
|---|---|---|---|
| Before the fix | 776,342 | 3,686 | about $1.6 |
| After the fix | 6,694 | 1,557 | about $0.029 |

If you follow the command order above, the slow question is sent 6 times in the state before the fix (once from `invoke.py --all` and 5 times from `measure.py run`), so the model cost is about $10. One run before the fix reads about 780,000 input tokens in under a minute. If your Amazon Bedrock tokens-per-minute quota for this model is low, requests are throttled.

These are estimates at list price. Check the prices that apply to you on the Amazon Bedrock pricing page. Runtime, CloudWatch and S3 cost extra. When you are done, delete what the demo created with `scripts/destroy.py`.

## License

This repo is released under the MIT No Attribution (MIT-0) license ([LICENSE](LICENSE)).
