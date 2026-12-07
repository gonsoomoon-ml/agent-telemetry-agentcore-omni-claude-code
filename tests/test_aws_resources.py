import json

import pytest

from fakes import FakeAws
from telemetry_demo import aws_resources, config, state
from telemetry_demo.aws_resources import deploy_runtime, destroy, permissions_policy, runtime_env, trust_policy

CODE_ARN = "arn:aws:bedrock-agentcore:us-west-2:123456789012:runtime/agenttelemetry_code_agent-abcdefghij"


@pytest.fixture
def fake_aws(monkeypatch, tmp_path):
    aws = FakeAws()
    monkeypatch.setattr(config, "session", lambda: aws)
    monkeypatch.setattr(config, "_account_id", None)
    monkeypatch.delenv("OMNI_SPACE_ID", raising=False)
    monkeypatch.delenv("OMNI_PROFILE_ID", raising=False)
    monkeypatch.setattr(aws_resources.time, "sleep", aws.sleeps.append)
    monkeypatch.setattr(state, "STATE_PATH", tmp_path / "state.json")
    package = tmp_path / "package.zip"
    package.write_bytes(b"zip")
    monkeypatch.setattr(aws_resources.packaging, "build_site", lambda: tmp_path / "site")
    monkeypatch.setattr(aws_resources.packaging, "package", lambda agent, site: package)
    aws.s3.buckets["bucket"] = {}
    return aws


def test_code_agent_cannot_call_another_runtime():
    p = permissions_policy("code_agent", "123456789012", None)
    assert not any("bedrock-agentcore:InvokeAgentRuntime" in s["Action"] for s in p["Statement"])


def test_doc_agent_can_call_only_the_code_agent():
    hits = [s for s in permissions_policy("doc_agent", "123456789012", CODE_ARN)["Statement"]
            if "bedrock-agentcore:InvokeAgentRuntime" in s["Action"]]
    assert len(hits) == 1 and hits[0]["Resource"] == [CODE_ARN, CODE_ARN + "/*"]


def test_logs_and_model_are_scoped():
    st = permissions_policy("code_agent", "123456789012", None)["Statement"]
    put = next(s for s in st if "logs:PutLogEvents" in s["Action"])
    assert all("/aws/bedrock-agentcore/runtimes/agenttelemetry_code_agent-" in r for r in put["Resource"])
    model = next(s for s in st if "bedrock:InvokeModel" in s["Action"])
    assert model["Resource"] == ["arn:aws:bedrock:us-west-2:123456789012:inference-profile/us.anthropic.claude-sonnet-5-5",
                                 "arn:aws:bedrock:*::foundation-model/anthropic.claude-sonnet-5-5*"]


def test_trust_names_the_service_and_the_account():
    s = trust_policy("123456789012")["Statement"][0]
    assert s["Principal"] == {"Service": "bedrock-agentcore.amazonaws.com"}
    assert s["Condition"] == {"StringEquals": {"aws:SourceAccount": "123456789012"}}


def test_runtime_env():
    assert runtime_env(CODE_ARN) == {"MODEL_ID": "us.anthropic.claude-sonnet-5-5", "DEMO_REGION": "us-west-2",
        "AWS_GENAI_CONTENT_EXTRACTION_OPT_OUT": "true",
        "OTEL_RESOURCE_ATTRIBUTES": "deployment.environment.name=demo", "CODE_AGENT_ARN": CODE_ARN}
    assert "CODE_AGENT_ARN" not in runtime_env(None)


def test_create_retries_while_the_role_settles(fake_aws):
    fake_aws.control.create_errors = ["ValidationException", "ValidationException"]
    deploy_runtime("code_agent", "bucket", "role-arn", {}, {})
    assert fake_aws.control.count("create_agent_runtime") == 3 and fake_aws.sleeps == [15, 15]
    sent = fake_aws.control.calls[-2][1]
    assert sent["agentRuntimeArtifact"]["codeConfiguration"]["code"]["s3"] == {"bucket": "bucket",
                                                                               "prefix": "code_agent/package.zip"}
    assert "code_agent/package.zip" in fake_aws.s3.buckets["bucket"]


def test_create_gives_up_after_eight_tries(fake_aws):
    fake_aws.control.create_errors = ["AccessDeniedException"] * 8
    with pytest.raises(Exception, match="AccessDeniedException"):
        deploy_runtime("code_agent", "bucket", "role-arn", {}, {})
    assert fake_aws.control.count("create_agent_runtime") == 8 and fake_aws.sleeps == [15] * 7


def test_deploy_updates_a_runtime_found_by_name(fake_aws):
    fake_aws.control.add("other_runtime")
    fake_aws.control.add("agenttelemetry_code_agent")
    st = {}
    deploy_runtime("code_agent", "bucket", "role-arn", {}, st)
    assert fake_aws.control.count("update_agent_runtime") == 1 and fake_aws.control.count("create_agent_runtime") == 0
    assert st["runtimes"]["code_agent"]["version"] == "2" and state.load() == st


def test_ensure_role_writes_the_inline_policy(fake_aws):
    arn = aws_resources.ensure_role("doc_agent", CODE_ARN)
    assert arn.endswith(":role/agenttelemetry-doc-agent")
    doc = json.loads(fake_aws.iam.roles["agenttelemetry-doc-agent"]["policies"]["agent"])
    assert doc == permissions_policy("doc_agent", "123456789012", CODE_ARN)


def _demo_account(aws):
    for agent in config.AGENTS:
        aws.control.add(config.runtime_name(agent))
        aws.iam.add(config.role_name(agent))
        aws.logs.groups.append(config.log_group_prefix(agent) + "abcdefghij-DEFAULT")
    aws.omni.create_alert(spaceId="space-1", name=config.ALERT_NAME)
    aws.s3.buckets.pop("bucket")
    aws.s3.buckets["agenttelemetry-code-abcdef0123"] = {"code_agent/package.zip": b"", "doc_agent/package.zip": b""}


def test_destroy_works_without_a_state_file(fake_aws):
    _demo_account(fake_aws)
    deleted = destroy({})
    assert len(deleted) == 8 and fake_aws.left() == []


def test_destroy_leaves_other_resources_alone(fake_aws):
    _demo_account(fake_aws)
    fake_aws.control.add("other_runtime")
    fake_aws.iam.add("other-role")
    fake_aws.s3.buckets["other-bucket"] = {"k": b""}
    fake_aws.logs.groups.append("/aws/bedrock-agentcore/runtimes/other_runtime-abcdefghij-DEFAULT")
    fake_aws.omni.create_alert(spaceId="space-1", name="other-alert")
    destroy({})
    assert sorted(fake_aws.left()) == sorted(["Runtime other_runtime", "role other-role", "bucket other-bucket",
                                              "alert other-alert",
                                              "log group /aws/bedrock-agentcore/runtimes/other_runtime-abcdefghij-DEFAULT"])


def test_destroy_with_nothing_there(fake_aws):
    fake_aws.s3.buckets.clear()
    state.save({"bucket": "gone"})
    assert destroy(state.load()) == [] and not state.STATE_PATH.exists()
