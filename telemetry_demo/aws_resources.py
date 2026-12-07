"""The AWS resources of the demo: one bucket, an execution role and a Runtime per agent, and their removal.

Every client comes from config.session() (us-west-2). Nothing here touches a resource without the demo's names.
"""
import json
import secrets
import time

from botocore.exceptions import BotoCoreError, ClientError

from telemetry_demo import config, omni, packaging, state
from telemetry_demo.masking import say

CREATE_TRIES, CREATE_STEP = 8, 15  # a new role takes a while before the service may use it
READY_TIMEOUT, READY_STEP = 900, 10
GONE_TIMEOUT, GONE_STEP = 300, 10
POLICY_NAME = "agent"
ALERT_NOT_CHECKED = "alert not checked"  # a line of destroy's list that is not a deleted resource


def _client(name: str):
    return config.session().client(name)


def _code(error: ClientError) -> str:
    return error.response["Error"]["Code"]


def trust_policy(account: str) -> dict:
    return {"Version": "2012-10-17", "Statement": [{
        "Effect": "Allow", "Principal": {"Service": "bedrock-agentcore.amazonaws.com"}, "Action": "sts:AssumeRole",
        "Condition": {"StringEquals": {"aws:SourceAccount": account}}}]}


def permissions_policy(agent: str, account: str, code_arn: str | None) -> dict:
    """What the agent's Runtime may do. code_arn is given for the document agent only: the one Runtime it may call."""
    region, name = config.REGION, config.runtime_name(agent)
    own_logs = f"arn:aws:logs:{region}:{account}:log-group:/aws/bedrock-agentcore/runtimes/{name}-*"
    identity = f"arn:aws:bedrock-agentcore:{region}:{account}:workload-identity-directory/default"
    foundation_model = config.MODEL_ID.removeprefix("us.")
    statements = [
        {"Effect": "Allow", "Action": ["logs:DescribeLogStreams", "logs:CreateLogGroup"], "Resource": [own_logs]},
        {"Effect": "Allow", "Action": ["logs:DescribeLogGroups"],
         "Resource": [f"arn:aws:logs:{region}:{account}:log-group:*"]},
        {"Effect": "Allow", "Action": ["logs:CreateLogStream", "logs:PutLogEvents"],
         "Resource": [own_logs + ":log-stream:*"]},
        {"Effect": "Allow", "Action": ["xray:PutTraceSegments", "xray:PutTelemetryRecords", "xray:GetSamplingRules",
                                       "xray:GetSamplingTargets"], "Resource": ["*"]},
        {"Effect": "Allow", "Action": ["cloudwatch:PutMetricData"], "Resource": ["*"],
         "Condition": {"StringEquals": {"cloudwatch:namespace": "bedrock-agentcore"}}},
        {"Effect": "Allow", "Action": ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
         "Resource": [f"arn:aws:bedrock:{region}:{account}:inference-profile/{config.MODEL_ID}",
                      f"arn:aws:bedrock:*::foundation-model/{foundation_model}*"]},
        {"Effect": "Allow", "Action": ["bedrock-agentcore:GetWorkloadAccessToken",
                                       "bedrock-agentcore:GetWorkloadAccessTokenForJWT",
                                       "bedrock-agentcore:GetWorkloadAccessTokenForUserId"],
         "Resource": [identity, f"{identity}/workload-identity/{name}-*"]},
    ]
    if code_arn:
        statements.append({"Effect": "Allow", "Action": ["bedrock-agentcore:InvokeAgentRuntime"],
                           "Resource": [code_arn, code_arn + "/*"]})
    return {"Version": "2012-10-17", "Statement": statements}


def runtime_env(code_arn: str | None) -> dict:
    env = {"MODEL_ID": config.MODEL_ID, "DEMO_REGION": config.REGION, "AWS_GENAI_CONTENT_EXTRACTION_OPT_OUT": "true",
           "OTEL_RESOURCE_ATTRIBUTES": f"deployment.environment.name={config.ENVIRONMENT}"}
    if code_arn:
        env["CODE_AGENT_ARN"] = code_arn
    return env


def _demo_buckets() -> list[str]:
    s3, names, token = _client("s3"), [], None
    while True:
        page = s3.list_buckets(Prefix=config.BUCKET_PREFIX, **({"ContinuationToken": token} if token else {}))
        names += [b["Name"] for b in page.get("Buckets", []) if b["Name"].startswith(config.BUCKET_PREFIX)]
        token = page.get("ContinuationToken")
        if not token:
            return names


def ensure_bucket(state_: dict) -> str:
    """The demo's bucket: the one in the state file, else one already named with the prefix, else a new one."""
    found = _demo_buckets()
    bucket = state_.get("bucket") if state_.get("bucket") in found else (found[0] if found else None)
    if bucket is None:
        bucket = f"{config.BUCKET_PREFIX}{secrets.token_hex(5)}"
        _client("s3").create_bucket(Bucket=bucket, CreateBucketConfiguration={"LocationConstraint": config.REGION})
        say(f"bucket {bucket} created")
    state_["bucket"] = bucket
    state.save(state_)
    return bucket


def ensure_role(agent: str, code_arn: str | None) -> str:
    """The agent's execution role, created when missing; its inline policy "agent" is written each time."""
    iam, name, account = _client("iam"), config.role_name(agent), config.account_id()
    try:
        arn = iam.get_role(RoleName=name)["Role"]["Arn"]
    except ClientError as e:
        if _code(e) != "NoSuchEntity":
            raise
        arn = iam.create_role(RoleName=name, AssumeRolePolicyDocument=json.dumps(trust_policy(account)),
                              Description=f"Execution role of the demo's {agent} on AgentCore Runtime")["Role"]["Arn"]
        say(f"role {name} created")
    iam.put_role_policy(RoleName=name, PolicyName=POLICY_NAME,
                        PolicyDocument=json.dumps(permissions_policy(agent, account, code_arn)))
    return arn


def find_runtime(agent: str) -> dict | None:
    """The list entry of the agent's Runtime, looked up by name through every page."""
    control, name, token = _client("bedrock-agentcore-control"), config.runtime_name(agent), None
    while True:
        page = control.list_agent_runtimes(maxResults=100, **({"nextToken": token} if token else {}))
        found = next((r for r in page.get("agentRuntimes", []) if r["agentRuntimeName"] == name), None)
        token = page.get("nextToken")
        if found or not token:
            return found


def _create(control, settings: dict) -> dict:
    for attempt in range(1, CREATE_TRIES + 1):
        try:
            return control.create_agent_runtime(**settings)
        except ClientError as e:
            if attempt == CREATE_TRIES or _code(e) not in ("ValidationException", "AccessDeniedException"):
                raise
            say(f"create_agent_runtime: {_code(e)} (try {attempt} of {CREATE_TRIES}, again in {CREATE_STEP}s)")
            time.sleep(CREATE_STEP)


def _wait_ready(control, name: str, rid: str, version: str) -> None:
    """Until GetAgentRuntime shows `version` READY; an older version that is READY does not count."""
    started = time.monotonic()
    while True:
        r = control.get_agent_runtime(agentRuntimeId=rid)
        if r.get("agentRuntimeVersion") == version:
            if r["status"] == "READY":
                return
            if r["status"].endswith("FAILED"):
                raise RuntimeError(f"Runtime {name} {r['status']}: {r.get('failureReason')}")
        if time.monotonic() - started > READY_TIMEOUT:
            raise TimeoutError(f"Runtime {name} not READY after {READY_TIMEOUT}s (status {r['status']})")
        time.sleep(READY_STEP)


def deploy_runtime(agent: str, bucket: str, role_arn: str, env: dict, state_: dict) -> str:
    """Package and upload the agent, then create its Runtime or update the one found by name. Returns the ARN."""
    control, name, key = _client("bedrock-agentcore-control"), config.runtime_name(agent), f"{agent}/package.zip"
    zip_path = packaging.package(agent, packaging.build_site())
    with open(zip_path, "rb") as body:
        _client("s3").put_object(Bucket=bucket, Key=key, Body=body)
    say(f"package {key} uploaded ({zip_path.stat().st_size / 1_000_000:.0f} MB)")
    settings = {
        "agentRuntimeArtifact": {"codeConfiguration": {"code": {"s3": {"bucket": bucket, "prefix": key}},
                                                       "runtime": "PYTHON_3_13",
                                                       "entryPoint": ["opentelemetry-instrument", "main.py"]}},
        "roleArn": role_arn,
        "networkConfiguration": {"networkMode": "PUBLIC"},
        "protocolConfiguration": {"serverProtocol": "HTTP"},
        "environmentVariables": env,
        "description": f"Demo {agent} (agent telemetry with CloudWatch Omni)",
    }
    found = find_runtime(agent)
    if found:
        made = control.update_agent_runtime(agentRuntimeId=found["agentRuntimeId"], **settings)
    else:
        made = _create(control, {"agentRuntimeName": name, **settings})
    rid, version = made["agentRuntimeId"], made["agentRuntimeVersion"]
    state_.setdefault("runtimes", {})[agent] = {"id": rid, "arn": made["agentRuntimeArn"], "version": version}
    state.save(state_)
    say(f"Runtime {name} {'updated' if found else 'created'}: version {version}, waiting for READY")
    started = time.monotonic()
    _wait_ready(control, name, rid, version)
    say(f"Runtime {name} READY ({int(time.monotonic() - started)}s)")
    return made["agentRuntimeArn"]


def _missing(call, *missing_codes: str) -> bool:
    """Run call(); True when it failed only because the thing is already gone."""
    try:
        call()
        return False
    except ClientError as e:
        if _code(e) in missing_codes:
            return True
        raise


def _error_kind(error: Exception) -> str:
    """The class name, and the code of a ClientError: never the message, which can hold the space ID."""
    return f"ClientError {_code(error)}" if isinstance(error, ClientError) else type(error).__name__


def _destroy_alert(state_: dict, deleted: list[str]) -> None:
    """The Omni alerts, in two passes: first the one in the state file, then every alert with the demo's name
    in every space (one made again after the state file was lost has the same name and another ID).

    Only a failed lookup by name (an account that does not use Omni) is passed over, with the line
    "alert not checked (...)". An alert that was found or stored and cannot be deleted stops destroy here."""
    if "alert" in state_:
        try:
            omni.delete_alerts(state_, omni.alerts_to_delete(state_))
        except (ClientError, BotoCoreError) as e:
            raise RuntimeError(f"alert not deleted: {_error_kind(e)}") from None
        state.save(state_)  # a later step can fail: the state file must not name an alert that is gone
        deleted.append(f"alert {config.ALERT_NAME}")
    try:
        found = omni.alerts_to_delete(state_)  # state_ holds no alert now: the lookup by name
    except (ClientError, BotoCoreError) as e:
        deleted.append(f"{ALERT_NOT_CHECKED} ({_error_kind(e)})")
        return
    try:
        if omni.delete_alerts(state_, found):
            deleted.append(f"alert {config.ALERT_NAME}")
    except (ClientError, BotoCoreError) as e:
        raise RuntimeError(f"alert not deleted: {_error_kind(e)}") from None


def _destroy_runtimes(deleted: list[str]) -> None:
    control = _client("bedrock-agentcore-control")
    for agent in config.AGENTS:
        found, name = find_runtime(agent), config.runtime_name(agent)
        if not found:
            continue
        rid = found["agentRuntimeId"]
        if _missing(lambda: control.delete_agent_runtime(agentRuntimeId=rid), "ResourceNotFoundException"):
            continue
        started = time.monotonic()
        while not _missing(lambda: control.get_agent_runtime(agentRuntimeId=rid), "ResourceNotFoundException"):
            if time.monotonic() - started > GONE_TIMEOUT:
                raise TimeoutError(f"Runtime {name} still there after {GONE_TIMEOUT}s")
            time.sleep(GONE_STEP)
        deleted.append(f"Runtime {name}")


def _destroy_roles(deleted: list[str]) -> None:
    iam = _client("iam")
    for agent in config.AGENTS:
        name = config.role_name(agent)
        _missing(lambda: iam.delete_role_policy(RoleName=name, PolicyName=POLICY_NAME), "NoSuchEntity")
        if not _missing(lambda: iam.delete_role(RoleName=name), "NoSuchEntity"):
            deleted.append(f"role {name}")


def _destroy_buckets(deleted: list[str]) -> None:
    s3 = _client("s3")
    for bucket in _demo_buckets():
        token = None
        while True:
            page = s3.list_objects_v2(Bucket=bucket, **({"ContinuationToken": token} if token else {}))
            keys = [{"Key": o["Key"]} for o in page.get("Contents", [])]
            if keys:
                s3.delete_objects(Bucket=bucket, Delete={"Objects": keys})
            token = page.get("NextContinuationToken")
            if not token:
                break
        s3.delete_bucket(Bucket=bucket)
        deleted.append(f"bucket {bucket}")


def _destroy_log_groups(deleted: list[str]) -> None:
    logs = _client("logs")
    for agent in config.AGENTS:
        token, names = None, []
        while True:
            page = logs.describe_log_groups(logGroupNamePrefix=config.log_group_prefix(agent),
                                            **({"nextToken": token} if token else {}))
            names += [g["logGroupName"] for g in page.get("logGroups", [])]
            token = page.get("nextToken")
            if not token:
                break
        for name in names:
            if not _missing(lambda: logs.delete_log_group(logGroupName=name), "ResourceNotFoundException"):
                deleted.append(f"log group {name}")


def destroy(state_: dict) -> list[str]:
    """Remove what the demo made, found by name, so it works without a state file; what is missing is skipped.
    The alert goes first, so that a later failure cannot leave it behind; nothing else runs until it is gone."""
    deleted: list[str] = []
    _destroy_alert(state_, deleted)
    _destroy_runtimes(deleted)
    _destroy_roles(deleted)
    _destroy_buckets(deleted)
    _destroy_log_groups(deleted)
    state.clear()
    return deleted
