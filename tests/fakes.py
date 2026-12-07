"""Test doubles shared by the tests."""
import io
import json


class FakeRuntime:
    """Stands in for the boto3 bedrock-agentcore client."""

    def __init__(self, body=None, error=None):
        self.body, self.error, self.calls = body, error, []

    def invoke_agent_runtime(self, **kw):
        self.calls.append(kw)
        if self.error:
            raise self.error
        return {"response": io.BytesIO(json.dumps(self.body).encode())}
