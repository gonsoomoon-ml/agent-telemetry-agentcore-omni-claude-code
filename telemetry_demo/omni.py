"""Read one run's trace back from the CloudWatch Omni query API and turn its spans into numbers;
create, read and delete the demo's one Omni alert."""
import os
import re
import time

from botocore.exceptions import BotoCoreError, ClientError

from telemetry_demo import config
from telemetry_demo.masking import say

_DONE = ("Complete", "Failed", "Cancelled")
QUERY_TIMEOUT_SECONDS = 120
_MATCHED = ("total_tokens", "tool_calls", "code_input_tokens")
ALERT_PROFILE_NAME = "DefaultAccessProfileForAsyncWorkflows"


def omni_client():
    return config.session().client("cloudwatchomni")


def run_sql(sql: str, omni=None) -> list[dict]:
    """Run one Omni SQL query in its own query session and return every row of every page."""
    client = omni or omni_client()
    session_id = client.start_telemetry_query_session(sessionName=config.PREFIX)["sessionId"]
    try:
        query_id = client.start_telemetry_query(sessionId=session_id, queryString=sql)["queryId"]
        deadline = time.monotonic() + QUERY_TIMEOUT_SECONDS
        while True:
            response = client.get_telemetry_query_results(queryId=query_id)
            if response["status"] in _DONE:
                break
            if time.monotonic() >= deadline:
                raise RuntimeError(f"Omni query still {response['status']} after {QUERY_TIMEOUT_SECONDS} s")
            time.sleep(1)
        if response["status"] != "Complete":
            raise RuntimeError(f"Omni query ended with status {response['status']}")
        rows = list(response.get("rows", []))
        while response.get("nextToken"):
            response = client.get_telemetry_query_results(queryId=query_id, nextToken=response["nextToken"])
            rows.extend(response.get("rows", []))
        return rows
    finally:
        client.stop_telemetry_query_session(sessionId=session_id)


def session_spans_sql(session_id: str, hours: int = 6) -> str:
    """Every span of the traces that carry this session ID, from the last `hours` hours."""
    if not re.fullmatch(r"[A-Za-z0-9-]+", session_id):
        raise ValueError(f"not a session ID: {session_id!r}")
    window = f"`@timestamp` BETWEEN NOW() - INTERVAL '{int(hours)} HOUR' AND NOW()"
    return f"""SELECT traceId, spanId, parentSpanId, name, kind,
       resource['attributes']['service.name'] AS service,
       attributes['gen_ai.usage.input_tokens'] AS in_tok,
       attributes['gen_ai.usage.output_tokens'] AS out_tok,
       CAST(durationNano AS DOUBLE) / 1e6 AS ms
FROM traces.default
WHERE {window}
  AND traceId IN (SELECT DISTINCT traceId FROM traces.default
                  WHERE {window}
                    AND attributes['session.id'] = '{session_id}')
LIMIT 1000"""


def _int(value) -> int:
    return int(float(value)) if value not in (None, "") else 0


def summarize(rows: list[dict]) -> dict | None:
    """The demo's numbers for one trace; None until the document agent's root span has arrived."""
    doc_service = config.runtime_name("doc_agent")
    root = next((r for r in rows if r.get("name") == "POST /invocations"
                 and str(r.get("service") or "").startswith(doc_service)), None)
    if root is None:
        return None
    # Strands writes each model call twice: a CLIENT span "chat <model>" and an INTERNAL span "chat".
    model_calls = [r for r in rows if r.get("kind") == "CLIENT" and str(r.get("name") or "").startswith("chat ")]
    input_tokens = sum(_int(r.get("in_tok")) for r in model_calls)
    output_tokens = sum(_int(r.get("out_tok")) for r in model_calls)
    code_agent_spans = [r for r in rows if r.get("name") == "invoke_agent code_agent"]
    return {"trace_id": root.get("traceId"),
            "trace_seconds": float(root["ms"]) / 1000,
            "total_tokens": input_tokens + output_tokens,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "llm_calls": len(model_calls),
            "tool_calls": sum(1 for r in rows if str(r.get("name") or "").startswith("execute_tool ")),
            "spans": len(rows),
            "code_input_tokens": sum(_int(r.get("in_tok")) for r in code_agent_spans)}


def _matches(summary: dict, expect: dict | None) -> bool:
    return expect is None or all(summary[key] == expect[key] for key in _MATCHED)


def _poll(query, sql: str) -> list[dict] | None:
    """One query; a failed one is reported by its kind only (no message text) and gives None."""
    try:
        return query(sql)
    except ClientError as error:
        say(f"Omni poll failed: ClientError {error.response.get('Error', {}).get('Code', '?')}; trying again")
    except (RuntimeError, BotoCoreError) as error:
        say(f"Omni poll failed: {type(error).__name__}; trying again")
    return None


def query_problem(query=run_sql) -> str | None:
    """One small query before any paid run: None when Omni answers, else the kind of the failure (no message text)."""
    try:
        query(session_spans_sql(f"{config.PREFIX}-check"))
    except ClientError as error:
        return f"ClientError {error.response.get('Error', {}).get('Code', '?')}"
    except (RuntimeError, BotoCoreError) as error:
        return type(error).__name__
    return None


def wait_for_trace(session_id: str, timeout: int = 900, every: int = 30, query=run_sql,
                   expect: dict | None = None) -> dict | None:
    """Query every `every` seconds until the root span is there and the span count stopped growing.

    With `expect` ({"total_tokens", "tool_calls", "code_input_tokens"} from the call record) a stable trace
    in which any of the three differs is taken as not fully arrived, and polling goes on until `timeout`.
    A failed poll is reported and tried again at the next turn.
    """
    sql = session_spans_sql(session_id)
    deadline = time.monotonic() + timeout
    previous_spans = None
    while True:
        rows = _poll(query, sql)
        if rows is not None:
            summary = summarize(rows)
            if summary is not None and summary["spans"] == previous_spans and _matches(summary, expect):
                return summary
            previous_spans = summary["spans"] if summary else None
        if time.monotonic() + every > deadline:
            return None
        time.sleep(every)


def space_and_profile(omni=None) -> tuple[str, str]:
    """The Omni space and access profile for the alert: OMNI_SPACE_ID and OMNI_PROFILE_ID when set,
    else the account's only space and its profile named ALERT_PROFILE_NAME. Never printed."""
    space_id, profile_id = os.environ.get("OMNI_SPACE_ID"), os.environ.get("OMNI_PROFILE_ID")
    if space_id and profile_id:
        return space_id, profile_id
    client = omni or omni_client()
    spaces = client.list_spaces()["items"]
    if len(spaces) == 1:
        space_id = spaces[0]["spaceId"]
        profile = next((p for p in client.list_access_profiles(spaceId=space_id)["items"]
                        if p["name"] == ALERT_PROFILE_NAME), None)
        if profile:
            return space_id, profile["profileId"]
        reason = f"the Omni space has no access profile named {ALERT_PROFILE_NAME}"
    else:
        reason = f"found {len(spaces)} Omni spaces, not one"
    raise RuntimeError(f"Omni alert: {reason}; set OMNI_SPACE_ID and OMNI_PROFILE_ID")


def alert_request(space_id: str, profile_id: str, threshold: int) -> dict:
    """The CreateAlert arguments: critical when one code agent run in the last 10 minutes read more input tokens
    than `threshold`; no run in the window gives 0, so OK. No notification channel."""
    return {"spaceId": space_id, "profileId": profile_id, "name": config.ALERT_NAME,
            "description": "Input tokens of one code agent run are above the threshold",
            "notificationsEnabled": False,
            "rule": {"telemetryRule": {
                "query": {"language": "SQL", "expression":
                    "SELECT COALESCE(MAX(CAST(attributes['gen_ai.usage.input_tokens'] AS DOUBLE)), 0) AS max_input_tokens "
                    "FROM traces.default WHERE `@timestamp` BETWEEN NOW() - INTERVAL '10 MINUTE' AND NOW() "
                    "AND name = 'invoke_agent code_agent'"},
                "condition": {"thresholdMode": "FIELD_VALUE", "thresholdField": "max_input_tokens",
                              "comparator": "GT", "criticalThreshold": float(threshold)},
                "evaluation": {"intervalSeconds": 300}, "noData": {"treatAs": "OK"}}}}


def create_alert(state: dict, threshold: int, omni=None) -> str:
    """Create the alert and record it in `state` (the caller saves it); the one already recorded is kept."""
    if "alert" in state:
        return state["alert"]["id"]
    client = omni or omni_client()
    space_id, profile_id = space_and_profile(client)
    alert_id = client.create_alert(**alert_request(space_id, profile_id, threshold))["alert"]["alertId"]
    state["alert"] = {"id": alert_id, "space_id": space_id}
    return alert_id


def alert_state(state: dict, omni=None) -> str:
    """"OK", "WARNING", "CRITICAL" or "NODATA" for the alert recorded in `state`."""
    if "alert" not in state:
        raise RuntimeError("no alert in the state file; run scripts/alert.py create")
    client = omni or omni_client()
    alert = state["alert"]
    return client.get_alert(spaceId=alert["space_id"], alertId=alert["id"])["alert"]["state"]["value"]


def find_alerts(space_id: str, omni=None) -> list[str]:
    """IDs of the alerts in the space named exactly config.ALERT_NAME, through every page."""
    client, ids, token = omni or omni_client(), [], None
    while True:
        page = client.list_alerts(spaceId=space_id, **({"nextToken": token} if token else {}))
        ids += [a["alertId"] for a in page.get("items", []) if a["name"] == config.ALERT_NAME]
        token = page.get("nextToken")
        if not token:
            return ids


def alert_spaces(omni=None) -> list[str]:
    """Where to look for the demo's alerts without a stored one: OMNI_SPACE_ID when set, else every space,
    through every page. Deleting needs no profile."""
    if os.environ.get("OMNI_SPACE_ID"):
        return [os.environ["OMNI_SPACE_ID"]]
    client, ids, token = omni or omni_client(), [], None
    while True:
        page = client.list_spaces(**({"nextToken": token} if token else {}))
        ids += [s["spaceId"] for s in page.get("items", [])]
        token = page.get("nextToken")
        if not token:
            return ids


def alerts_to_delete(state: dict, omni=None) -> list[tuple[str, str]]:
    """(space ID, alert ID) of the alert recorded in `state`; without one, of every alert named config.ALERT_NAME
    in each space of alert_spaces. The lookup only: nothing is deleted."""
    if "alert" in state:
        return [(state["alert"]["space_id"], state["alert"]["id"])]
    client = omni or omni_client()
    return [(space_id, alert_id) for space_id in alert_spaces(client) for alert_id in find_alerts(space_id, client)]


def delete_alerts(state: dict, found: list[tuple[str, str]], omni=None) -> bool:
    """Delete the alerts alerts_to_delete found, then drop the recorded one from `state`. False when none."""
    if found:
        client = omni or omni_client()
        for space_id, alert_id in found:  # DeleteAlert gives no error for an alert that is already gone
            client.delete_alert(spaceId=space_id, alertId=alert_id)
    state.pop("alert", None)
    return bool(found)


def delete_alert(state: dict, omni=None) -> bool:
    """Delete the alert recorded in `state` (and drop it from `state`); without one, every alert named
    config.ALERT_NAME in each space of alert_spaces. False when there was none to delete."""
    client = omni or omni_client()
    return delete_alerts(state, alerts_to_delete(state, client), client)
