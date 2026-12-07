import importlib
import re

import pytest

from telemetry_demo import config


def test_names():
    assert config.runtime_name("code_agent") == "agenttelemetry_code_agent"
    assert config.role_name("doc_agent") == "agenttelemetry-doc-agent"
    assert config.log_group_prefix("doc_agent") == "/aws/bedrock-agentcore/runtimes/agenttelemetry_doc_agent-"


def test_session_id_is_new_each_time_and_long_enough():
    sid = config.new_session_id("slow")
    assert re.fullmatch(r"agenttelemetry-slow-\d{8}-\d{6}-[a-z]{12}", sid) and len(sid) >= 33
    assert config.new_session_id("slow") != sid


def test_region_is_explicit(monkeypatch):
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    assert config.session().region_name == "us-west-2"


@pytest.mark.parametrize("value", ["", None])
def test_empty_region_and_model_mean_the_default(value, monkeypatch):
    for name in ("DEMO_REGION", "DEMO_MODEL_ID"):
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)
    try:
        module = importlib.reload(config)
        assert module.REGION == "us-west-2" and module.MODEL_ID == "us.anthropic.claude-sonnet-5-5"
    finally:
        monkeypatch.undo()
        importlib.reload(config)
