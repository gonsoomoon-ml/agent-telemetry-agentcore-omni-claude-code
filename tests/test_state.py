import pytest

from telemetry_demo import state


@pytest.fixture(autouse=True)
def tmp_state(monkeypatch, tmp_path):
    monkeypatch.setattr(state, "STATE_PATH", tmp_path / "s.json")


def test_state_round_trip_and_mode():
    assert state.load() == {}
    state.save({"bucket": "b"})
    assert state.load() == {"bucket": "b"} and (state.STATE_PATH.stat().st_mode & 0o777) == 0o600
    state.clear()
    assert state.load() == {}
