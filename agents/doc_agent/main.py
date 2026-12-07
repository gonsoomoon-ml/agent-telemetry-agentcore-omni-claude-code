"""Entry point of the document agent on AgentCore Runtime."""
from bedrock_agentcore.runtime import BedrockAgentCoreApp

import doc_agent

app = BedrockAgentCoreApp()


@app.entrypoint
def invoke(payload, context=None):
    session_id = getattr(context, "session_id", None) or str(payload.get("session_id", ""))
    return doc_agent.run(str(payload.get("prompt", "")), session_id)


if __name__ == "__main__":
    app.run()
