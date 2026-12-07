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


def _client_error(code: str, operation: str):
    from botocore.exceptions import ClientError

    return ClientError({"Error": {"Code": code, "Message": f"fake {code}"}}, operation)


class _Recorder:
    def __init__(self):
        self.calls = []

    def _call(self, name, kw):
        self.calls.append((name, kw))

    def count(self, name):
        return sum(1 for called, _ in self.calls if called == name)


class FakeControl(_Recorder):
    """bedrock-agentcore-control: Runtimes by name, one per list page so paging is exercised."""

    def __init__(self):
        super().__init__()
        self.runtimes, self.create_errors = {}, []

    def add(self, name):
        rid = f"{name}-abcdefghij"
        self.runtimes[rid] = {"agentRuntimeName": name, "agentRuntimeId": rid, "agentRuntimeVersion": "1",
                              "agentRuntimeArn": f"arn:aws:bedrock-agentcore:us-west-2:123456789012:runtime/{rid}"}
        return rid

    def list_agent_runtimes(self, **kw):
        self._call("list_agent_runtimes", kw)
        items = list(self.runtimes.values())
        start = int(kw.get("nextToken", 0))
        page = {"agentRuntimes": [dict(r) for r in items[start:start + 1]]}
        if start + 1 < len(items):
            page["nextToken"] = str(start + 1)
        return page

    def _made(self, rid):
        r = self.runtimes[rid]
        return {"agentRuntimeId": rid, "agentRuntimeArn": r["agentRuntimeArn"],
                "agentRuntimeVersion": r["agentRuntimeVersion"], "status": "CREATING"}

    def create_agent_runtime(self, **kw):
        self._call("create_agent_runtime", kw)
        if self.create_errors:
            raise _client_error(self.create_errors.pop(0), "CreateAgentRuntime")
        return self._made(self.add(kw["agentRuntimeName"]))

    def update_agent_runtime(self, **kw):
        self._call("update_agent_runtime", kw)
        r = self.runtimes[kw["agentRuntimeId"]]
        r["agentRuntimeVersion"] = str(int(r["agentRuntimeVersion"]) + 1)
        return self._made(kw["agentRuntimeId"])

    def get_agent_runtime(self, **kw):
        self._call("get_agent_runtime", kw)
        if kw["agentRuntimeId"] not in self.runtimes:
            raise _client_error("ResourceNotFoundException", "GetAgentRuntime")
        return {**self.runtimes[kw["agentRuntimeId"]], "status": "READY"}

    def delete_agent_runtime(self, **kw):
        self._call("delete_agent_runtime", kw)
        del self.runtimes[kw["agentRuntimeId"]]
        return {"status": "DELETING"}


class FakeIam(_Recorder):
    def __init__(self):
        super().__init__()
        self.roles = {}

    def add(self, name):
        self.roles[name] = {"Arn": f"arn:aws:iam::123456789012:role/{name}", "policies": {"agent": "{}"}}

    def _role(self, name, operation):
        if name not in self.roles:
            raise _client_error("NoSuchEntity", operation)
        return self.roles[name]

    def get_role(self, **kw):
        self._call("get_role", kw)
        return {"Role": {"RoleName": kw["RoleName"], "Arn": self._role(kw["RoleName"], "GetRole")["Arn"]}}

    def create_role(self, **kw):
        self._call("create_role", kw)
        self.add(kw["RoleName"])
        self.roles[kw["RoleName"]]["policies"] = {}
        return {"Role": {"RoleName": kw["RoleName"], "Arn": self.roles[kw["RoleName"]]["Arn"]}}

    def put_role_policy(self, **kw):
        self._call("put_role_policy", kw)
        self._role(kw["RoleName"], "PutRolePolicy")["policies"][kw["PolicyName"]] = kw["PolicyDocument"]

    def delete_role_policy(self, **kw):
        self._call("delete_role_policy", kw)
        policies = self._role(kw["RoleName"], "DeleteRolePolicy")["policies"]
        if kw["PolicyName"] not in policies:
            raise _client_error("NoSuchEntity", "DeleteRolePolicy")
        del policies[kw["PolicyName"]]

    def delete_role(self, **kw):
        self._call("delete_role", kw)
        if self._role(kw["RoleName"], "DeleteRole")["policies"]:
            raise _client_error("DeleteConflict", "DeleteRole")
        del self.roles[kw["RoleName"]]


class FakeS3(_Recorder):
    """S3 with one object per list page so paging is exercised."""

    def __init__(self):
        super().__init__()
        self.buckets = {}

    def list_buckets(self, **kw):
        self._call("list_buckets", kw)
        names = [n for n in self.buckets if n.startswith(kw.get("Prefix", ""))]
        return {"Buckets": [{"Name": n} for n in names]}

    def create_bucket(self, **kw):
        self._call("create_bucket", kw)
        self.buckets[kw["Bucket"]] = {}

    def put_object(self, **kw):
        self._call("put_object", kw)
        self.buckets[kw["Bucket"]][kw["Key"]] = kw["Body"].read()

    def list_objects_v2(self, **kw):
        self._call("list_objects_v2", kw)
        keys = [k for k in sorted(self.buckets[kw["Bucket"]]) if k > kw.get("ContinuationToken", "")]
        page = {"Contents": [{"Key": k} for k in keys[:1]], "IsTruncated": len(keys) > 1}
        if page["IsTruncated"]:
            page["NextContinuationToken"] = keys[0]  # like S3: the token marks a key, so deletes do not skip any
        return page

    def delete_objects(self, **kw):
        self._call("delete_objects", kw)
        for o in kw["Delete"]["Objects"]:
            self.buckets[kw["Bucket"]].pop(o["Key"], None)

    def delete_bucket(self, **kw):
        self._call("delete_bucket", kw)
        if self.buckets[kw["Bucket"]]:
            raise _client_error("BucketNotEmpty", "DeleteBucket")
        del self.buckets[kw["Bucket"]]


class FakeLogs(_Recorder):
    def __init__(self):
        super().__init__()
        self.groups = []

    def describe_log_groups(self, **kw):
        self._call("describe_log_groups", kw)
        names = [g for g in self.groups if g.startswith(kw.get("logGroupNamePrefix", ""))]
        return {"logGroups": [{"logGroupName": g} for g in names]}

    def delete_log_group(self, **kw):
        self._call("delete_log_group", kw)
        self.groups.remove(kw["logGroupName"])


class FakeSts:
    def get_caller_identity(self):
        return {"Account": "123456789012"}


class FakeAws:
    """The clients a deploy or destroy uses, handed out by a fake config.session()."""

    def __init__(self):
        self.control, self.iam, self.s3, self.logs = FakeControl(), FakeIam(), FakeS3(), FakeLogs()
        self.sleeps = []
        self._clients = {"bedrock-agentcore-control": self.control, "iam": self.iam, "s3": self.s3,
                         "logs": self.logs, "sts": FakeSts()}

    def client(self, name):
        return self._clients[name]

    def left(self):
        """Every resource still in the fake account, as "kind name"."""
        return ([f"Runtime {r['agentRuntimeName']}" for r in self.control.runtimes.values()]
                + [f"role {n}" for n in self.iam.roles] + [f"bucket {n}" for n in self.s3.buckets]
                + [f"log group {g}" for g in self.logs.groups])
