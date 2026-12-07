import sys

import pytest

from telemetry_demo import config

sys.path.insert(0, str(config.REPO / "scripts"))
import destroy  # noqa: E402


def must_not_run(*args, **kwargs):
    pytest.fail("the destroy path ran")


@pytest.mark.parametrize("argv, code", [(["--help"], 0), (["--yes"], 2)])
def test_arguments_are_parsed_before_anything_is_deleted(argv, code, monkeypatch, capsys):
    monkeypatch.setattr(destroy.aws_resources, "destroy", must_not_run)
    monkeypatch.setattr(destroy.state, "load", must_not_run)
    monkeypatch.setattr(config, "session", must_not_run)
    monkeypatch.setattr(sys, "argv", ["destroy.py", *argv])
    with pytest.raises(SystemExit) as stop:
        destroy.main()
    assert stop.value.code == code
    if code == 0:
        assert "without asking" in capsys.readouterr().out


def test_a_failed_destroy_says_what_to_do_next(monkeypatch, capsys):
    def fail(state_):
        raise RuntimeError("alert not deleted: ClientError AccessDeniedException")
    monkeypatch.setattr(destroy.aws_resources, "destroy", fail)
    monkeypatch.setattr(destroy.state, "load", lambda: {})
    monkeypatch.setattr(sys, "argv", ["destroy.py"])
    with pytest.raises(SystemExit) as stop:
        destroy.main()
    assert stop.value.code == 1
    assert capsys.readouterr().out.splitlines() == [
        "FAILED: RuntimeError: alert not deleted: ClientError AccessDeniedException",
        "Part may already be deleted. Fix the cause and run scripts/destroy.py again: it finds what is left by name."]
