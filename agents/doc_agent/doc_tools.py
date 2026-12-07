"""Tools and system prompt of the document agent."""
import json
import os
import re

import boto3
from botocore.config import Config
from strands import tool

import spec_docs

SYSTEM_PROMPT = """You answer design questions from network engineers.
Use lookup_spec for what the standard says. Use ask_code_agent for where the in-house code implements it;
pass it the engineer's whole question translated into English, without leaving out or narrowing any part,
and with file paths unchanged.
If the question is not about the in-house code, do not call ask_code_agent.
Call each tool at most once.
Answer in Korean, in at most 6 lines in total and without headings, and answer only with what the tool results contain.
Keep every file path and symbol name from the code agent's answer exactly as written."""


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def lookup_spec(topic: str) -> str:
    """Look up what the standard says about a topic.

    Args:
        topic: The topic or a few key words, in English, for example "retransmission timer".
    """
    wanted = " ".join(_words(topic))
    words = _words(topic)
    hits = [text for key, text in spec_docs.SPEC.items()
            if wanted and (key in wanted or wanted in key or all(w in key for w in words))]
    if hits:
        return "\n\n".join(hits)
    return "no such topic. Topics: " + ", ".join(spec_docs.SPEC)


def runtime_client():
    return boto3.Session(region_name=os.environ["DEMO_REGION"]).client(
        "bedrock-agentcore", config=Config(read_timeout=600, retries={"max_attempts": 1}))


def _add_code_agent_call(seen: dict, tool_calls, usage) -> None:
    """Add one code agent call to seen["code_agent"]: tool calls and every usage counter summed over the run."""
    previous = seen.get("code_agent")
    if previous is None:
        seen["code_agent"] = {"tool_calls": tool_calls, "usage": usage}
        return
    total = dict(previous["usage"] or {})
    for key, value in (usage or {}).items():
        total[key] = total.get(key, 0) + value
    seen["code_agent"] = {"tool_calls": (previous["tool_calls"] or 0) + (tool_calls or 0), "usage": total}


def make_ask_code_agent(session_id: str, seen: dict, client=None):
    def ask_code_agent(question: str) -> str:
        """Ask the code agent where the in-house code implements something.

        Args:
            question: The question for the code agent. Pass a file path from the user's question unchanged.
        """
        try:
            runtime = client or runtime_client()
            response = runtime.invoke_agent_runtime(
                agentRuntimeArn=os.environ["CODE_AGENT_ARN"], runtimeSessionId=session_id,
                payload=json.dumps({"prompt": question}).encode())
            body = json.loads(response["response"].read())
            _add_code_agent_call(seen, body.get("tool_calls"), body.get("usage"))
            return body["answer"]
        except Exception as e:
            return f"ERROR: the code agent call failed ({type(e).__name__})"

    return ask_code_agent
