"""Builds the code agent and runs one question. The same in both demo states; only code_tools changes."""
import os

from strands import Agent
from strands.models import BedrockModel

import code_tools


def run(prompt: str) -> dict:
    model = BedrockModel(model_id=os.environ["MODEL_ID"], region_name=os.environ["DEMO_REGION"], max_tokens=800)
    agent = Agent(name="code_agent", model=model, tools=code_tools.TOOLS, system_prompt=code_tools.SYSTEM_PROMPT,
                  callback_handler=None)
    result = agent(prompt)
    # Counted from the run's metrics: the default conversation manager trims agent.messages to 40 after the run.
    tool_calls = sum(metrics.call_count for metrics in result.metrics.tool_metrics.values())
    return {"agent": "code_agent", "answer": str(result).strip(), "tool_calls": tool_calls,
            "usage": dict(result.metrics.accumulated_usage)}
