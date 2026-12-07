"""Builds the document agent and runs one question."""
import os

from strands import Agent, tool
from strands.models import BedrockModel

import doc_tools


def run(prompt: str, session_id: str) -> dict:
    seen: dict = {}
    model = BedrockModel(model_id=os.environ["MODEL_ID"], region_name=os.environ["DEMO_REGION"], max_tokens=2000)
    agent = Agent(name="doc_agent", model=model,
                  tools=[tool(doc_tools.lookup_spec), tool(doc_tools.make_ask_code_agent(session_id, seen))],
                  system_prompt=doc_tools.SYSTEM_PROMPT, callback_handler=None)
    result = agent(prompt)
    # Counted from the run's metrics: the default conversation manager trims agent.messages after the run.
    tool_calls = sum(metrics.call_count for metrics in result.metrics.tool_metrics.values())
    return {"agent": "doc_agent", "answer": str(result).strip(), "tool_calls": tool_calls,
            "usage": dict(result.metrics.accumulated_usage), "code_agent": seen.get("code_agent")}
