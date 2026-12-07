"""Builds the code agent and runs one question. The same in both demo states; only code_tools changes."""
import os

from strands import Agent
from strands.models import BedrockModel

import code_tools

ROLE_PROMPT = """You find where things are implemented in an in-house C code base (the MAC layer of a radio base station).
Naming in this code base: identifiers are snake_case and use short forms. Retransmission is rtx or retx, acknowledgement is ack, downlink is dl, parameters are params.
Answer in at most 5 short lines, one implementation point per line: `file: symbol - what it does`.
For each point, name the function that does it, at the place where it is defined. For a setting, name the constant that defines its value.
Write plain text without markdown. Answer only with what your tool showed you."""


def run(prompt: str) -> dict:
    model = BedrockModel(model_id=os.environ["MODEL_ID"], region_name=os.environ["DEMO_REGION"], max_tokens=2000)
    agent = Agent(name="code_agent", model=model, tools=code_tools.TOOLS,
                  system_prompt=ROLE_PROMPT + "\n\n" + code_tools.SYSTEM_PROMPT,
                  callback_handler=None)
    result = agent(prompt)
    # Counted from the run's metrics: the default conversation manager trims agent.messages to 40 after the run.
    tool_calls = sum(metrics.call_count for metrics in result.metrics.tool_metrics.values())
    return {"agent": "code_agent", "answer": str(result).strip(), "tool_calls": tool_calls,
            "usage": dict(result.metrics.accumulated_usage)}
