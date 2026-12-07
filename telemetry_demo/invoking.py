"""Send one question to the deployed document agent and record what came back."""
import json
import sys
import time

from botocore.config import Config

from telemetry_demo import config
from telemetry_demo.questions import Question

# sample_repo sits beside the code agent, which is packaged with its files at the top of the zip.
_CODE_AGENT_DIR = str(config.REPO / "agents" / "code_agent")
if _CODE_AGENT_DIR not in sys.path:
    sys.path.append(_CODE_AGENT_DIR)
import sample_repo  # noqa: E402


def points_found(answer: str) -> int:
    """How many EXPECTED_POINTS have both their file and their symbol in the answer."""
    return sum(1 for path, symbol in sample_repo.EXPECTED_POINTS if path in answer and symbol in answer)


def runtime_client():
    return config.session().client("bedrock-agentcore", config=Config(read_timeout=900, retries={"max_attempts": 1}))


def invoke(question: Question, state: dict, client=None) -> dict:
    runtime = client or runtime_client()
    session = config.new_session_id(question.id)
    start = time.monotonic()
    response = runtime.invoke_agent_runtime(
        agentRuntimeArn=state["runtimes"]["doc_agent"]["arn"], runtimeSessionId=session,
        payload=json.dumps({"prompt": question.text}).encode())
    body = json.loads(response["response"].read())
    seconds = round(time.monotonic() - start, 1)
    code = body.get("code_agent")
    return {"question": question.id, "session": session, "seconds": seconds, "answer": body["answer"],
            "doc": {"tool_calls": body["tool_calls"], "usage": body["usage"]},
            "code": {"tool_calls": code["tool_calls"], "usage": code["usage"]} if code else None,
            "points_found": points_found(body["answer"])}
