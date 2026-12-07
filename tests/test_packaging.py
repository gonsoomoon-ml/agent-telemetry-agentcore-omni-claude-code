import os
import zipfile

from telemetry_demo import packaging


def test_zip_holds_the_agent_files_and_the_site(tmp_path, monkeypatch):
    monkeypatch.setattr(packaging, "BUILD", tmp_path)
    site = tmp_path / "site"
    (site / "strands" / "__pycache__").mkdir(parents=True)
    (site / "strands" / "__init__.py").write_text("")
    (site / "strands" / "__pycache__" / "x.pyc").write_bytes(b"")
    names = set(zipfile.ZipFile(packaging.package("code_agent", site)).namelist())
    assert {"main.py", "code_tools.py", "sample_repo/mac/dl_harq_entity.c", "strands/__init__.py"} <= names
    assert not any("__pycache__" in n for n in names)


def test_build_site_runs_uv_once(tmp_path, monkeypatch):
    monkeypatch.setattr(packaging, "BUILD", tmp_path)
    runs = []

    def fake_run(cmd, check, env):
        runs.append((cmd, env["UV_NO_CONFIG"]))
        os.makedirs(cmd[cmd.index("--target") + 1])

    monkeypatch.setattr(packaging.subprocess, "run", fake_run)
    assert packaging.build_site() == tmp_path / "site" and (tmp_path / "site").is_dir()
    packaging.build_site()
    assert len(runs) == 1 and runs[0][1] == "1"
    cmd = runs[0][0]
    assert cmd[:2] == ["uv", "pip"] and cmd[cmd.index("--python-platform") + 1] == "aarch64-manylinux2014"
    assert cmd[cmd.index("-r") + 1].endswith("agents/requirements.txt")
