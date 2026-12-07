"""Entry point of the code agent on AgentCore Runtime."""
from bedrock_agentcore.runtime import BedrockAgentCoreApp

import code_agent

app = BedrockAgentCoreApp()


@app.entrypoint
def invoke(payload, context=None):
    return code_agent.run(str(payload.get("prompt", "")))


if __name__ == "__main__":
    app.run()
