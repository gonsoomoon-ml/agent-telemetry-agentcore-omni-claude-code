import pytest
from botocore.exceptions import ClientError

from fakes import FakeOmni
from telemetry_demo import omni, state
from telemetry_demo.aws_resources import destroy
from test_aws_resources import fake_aws  # noqa: F401  (the fixture)


@pytest.fixture(autouse=True)
def no_omni_variables(monkeypatch, tmp_path):
    monkeypatch.delenv("OMNI_SPACE_ID", raising=False)
    monkeypatch.delenv("OMNI_PROFILE_ID", raising=False)
    monkeypatch.setattr(state, "STATE_PATH", tmp_path / "state.json")


def test_alert_request():
    r = omni.alert_request("space-1", "profile-1", 20000)
    rule = r["rule"]["telemetryRule"]
    assert r["name"] == "agenttelemetry-code-agent-input-tokens" and r["notificationsEnabled"] is False
    assert (r["spaceId"], r["profileId"]) == ("space-1", "profile-1")
    assert "`@timestamp` BETWEEN NOW() - INTERVAL '10 MINUTE' AND NOW()" in rule["query"]["expression"]
    assert "name = 'invoke_agent code_agent'" in rule["query"]["expression"] and rule["query"]["language"] == "SQL"
    # An empty window gives 0, not an empty value that would read as CRITICAL.
    assert ("SELECT COALESCE(MAX(CAST(attributes['gen_ai.usage.input_tokens'] AS DOUBLE)), 0) AS max_input_tokens "
            in rule["query"]["expression"])
    assert rule["condition"] == {"thresholdMode": "FIELD_VALUE", "thresholdField": "max_input_tokens",
                                 "comparator": "GT", "criticalThreshold": 20000.0}
    assert rule["evaluation"] == {"intervalSeconds": 300} and rule["noData"] == {"treatAs": "OK"}


def test_environment_variables_win(monkeypatch):
    monkeypatch.setenv("OMNI_SPACE_ID", "space-9"); monkeypatch.setenv("OMNI_PROFILE_ID", "profile-9")
    assert omni.space_and_profile(omni=FakeOmni(spaces=2)) == ("space-9", "profile-9")


def test_one_space_is_found_and_two_are_an_error(monkeypatch):     # both variables unset
    assert omni.space_and_profile(omni=FakeOmni(spaces=1)) == ("space-1", "profile-async")
    with pytest.raises(RuntimeError, match="OMNI_SPACE_ID"):
        omni.space_and_profile(omni=FakeOmni(spaces=2))


def test_create_twice_makes_one_alert():
    fake, st = FakeOmni(spaces=1), {}
    assert omni.create_alert(st, 20000, omni=fake) == omni.create_alert(st, 20000, omni=fake)
    assert fake.count("create_alert") == 1 and st["alert"]["space_id"] == "space-1"


def test_state_and_delete():
    fake, st = FakeOmni(spaces=1), {}
    omni.create_alert(st, 20000, omni=fake)
    assert omni.alert_state(st, omni=fake) == "OK"
    assert omni.delete_alert(st, omni=fake) is True and "alert" not in st and omni.delete_alert(st, omni=fake) is False


def test_delete_without_state_finds_the_alert_by_name():
    fake = FakeOmni(spaces=1)
    lost = omni.create_alert({}, 20000, omni=fake)                 # made, and then the state file was lost
    fake.create_alert(**{**omni.alert_request("space-1", "profile-async", 1), "name": "someone-elses"})
    assert omni.find_alerts("space-1", omni=fake) == [lost]
    assert omni.delete_alert({}, omni=fake) is True and omni.find_alerts("space-1", omni=fake) == []
    assert omni.delete_alert({}, omni=fake) is False and fake.count("delete_alert") == 1      # the other alert is left


def test_destroy_deletes_the_alert_first(fake_aws):  # noqa: F811
    st = {}; omni.create_alert(st, 20000, omni=fake_aws.omni)
    assert destroy(st)[0].startswith("alert ")


def test_a_failed_alert_delete_stops_destroy_and_names_only_the_step(fake_aws):  # noqa: F811
    fake_aws.control.add("agenttelemetry_code_agent")
    st = {}; omni.create_alert(st, 20000, omni=fake_aws.omni)

    def refuse(**kw):
        raise ClientError({"Error": {"Code": "AccessDeniedException", "Message": "no access to space-1"}},
                          "DeleteAlert")
    fake_aws.omni.delete_alert = refuse
    with pytest.raises(RuntimeError) as failed:
        destroy(st)
    assert str(failed.value) == "alert not deleted: ClientError AccessDeniedException"
    assert fake_aws.control.count("list_agent_runtimes") == 0 and st["alert"]["space_id"] == "space-1"


def test_a_recorded_alert_that_is_already_gone_is_dropped():
    fake, st = FakeOmni(spaces=1), {"alert": {"id": "alert-abcdefghij", "space_id": "space-1"}}
    omni.delete_alert(st, omni=fake)
    assert "alert" not in st and fake.count("delete_alert") == 1


def test_delete_without_state_looks_in_every_space():
    fake = FakeOmni(spaces=2)
    fake.space_page = 1
    fake.create_alert(**omni.alert_request("space-2", "profile-async", 1))
    fake.create_alert(**{**omni.alert_request("space-2", "profile-async", 1), "name": "someone-elses"})
    assert omni.alert_spaces(omni=fake) == ["space-1", "space-2"]
    assert omni.delete_alert({}, omni=fake) is True
    assert [a["name"] for a in fake.alerts.values()] == ["someone-elses"]


def test_delete_without_any_space_finds_nothing():
    fake = FakeOmni(spaces=0)
    assert omni.delete_alert({}, omni=fake) is False and fake.count("delete_alert") == 0


def test_the_space_variable_alone_is_enough_to_delete(monkeypatch):
    monkeypatch.setenv("OMNI_SPACE_ID", "space-2")
    fake = FakeOmni(spaces=0)
    fake.create_alert(**omni.alert_request("space-2", "profile-async", 1))
    assert omni.delete_alert({}, omni=fake) is True and fake.alerts == {} and fake.count("list_spaces") == 0


def _refuse(**kw):
    raise ClientError({"Error": {"Code": "AccessDeniedException", "Message": "no access to space-1"}}, "ListSpaces")


def test_destroy_goes_on_when_the_alert_lookup_fails(fake_aws):  # noqa: F811
    fake_aws.control.add("agenttelemetry_code_agent")
    fake_aws.omni.list_spaces = _refuse
    deleted = destroy({})
    assert deleted[0] == "alert not checked (ClientError AccessDeniedException)"
    assert "Runtime agenttelemetry_code_agent" in deleted and fake_aws.control.runtimes == {}


def test_destroy_stops_when_a_stored_alert_cannot_be_deleted(fake_aws):  # noqa: F811
    fake_aws.control.add("agenttelemetry_code_agent")
    st = {}; omni.create_alert(st, 20000, omni=fake_aws.omni)
    fake_aws.omni.delete_alert = _refuse
    before = fake_aws.left()
    with pytest.raises(RuntimeError, match="^alert not deleted: ClientError AccessDeniedException$"):
        destroy(st)
    assert "alert" in st and fake_aws.left() == before and fake_aws.control.count("list_agent_runtimes") == 0


def test_destroy_stops_when_a_found_alert_cannot_be_deleted(fake_aws):  # noqa: F811
    fake_aws.control.add("agenttelemetry_code_agent")
    omni.create_alert({}, 20000, omni=fake_aws.omni)                # made, and then the state file was lost
    fake_aws.omni.delete_alert = _refuse
    before = fake_aws.left()
    with pytest.raises(RuntimeError, match="^alert not deleted: ClientError AccessDeniedException$"):
        destroy({})
    assert fake_aws.left() == before and fake_aws.control.count("list_agent_runtimes") == 0


def test_a_later_destroy_failure_leaves_no_deleted_alert_in_the_state_file(fake_aws):  # noqa: F811
    st = {"bucket": "bucket"}; omni.create_alert(st, 20000, omni=fake_aws.omni); state.save(st)

    def fail(**kw):
        raise ClientError({"Error": {"Code": "ThrottlingException", "Message": "slow down"}}, "ListAgentRuntimes")
    fake_aws.control.list_agent_runtimes = fail
    with pytest.raises(ClientError):
        destroy(state.load())
    assert fake_aws.omni.alerts == {} and state.load() == {"bucket": "bucket"}
    assert state.STATE_PATH.stat().st_mode & 0o777 == 0o600


def test_one_destroy_removes_a_stored_alert_and_a_lost_one_of_the_same_name(fake_aws):  # noqa: F811
    omni.create_alert({}, 20000, omni=fake_aws.omni)                # made, and then the state file was lost
    st = {}; omni.create_alert(st, 20000, omni=fake_aws.omni)       # made again: same name, a new ID, stored
    deleted = destroy(st)
    assert fake_aws.omni.alerts == {} and "alert" not in st
    assert deleted[0] == "alert agenttelemetry-code-agent-input-tokens"
