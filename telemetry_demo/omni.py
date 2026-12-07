"""Read one run's trace back from the CloudWatch Omni query API and turn its spans into numbers."""
import re
import time

from botocore.exceptions import BotoCoreError, ClientError

from telemetry_demo import config
from telemetry_demo.masking import say

_DONE = ("Complete", "Failed", "Cancelled")
QUERY_TIMEOUT_SECONDS = 120
_MATCHED = ("total_tokens", "tool_calls", "code_input_tokens")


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
