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
