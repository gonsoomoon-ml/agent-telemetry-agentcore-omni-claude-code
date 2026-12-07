"""Build the zip a Runtime runs: the agent's files plus its packages, built for the Runtime's platform."""
import os
import shutil
import subprocess
import zipfile
from pathlib import Path

from telemetry_demo import config

BUILD = config.REPO / "build"


def build_site() -> Path:
    """build/site: the packages of agents/requirements.txt for Python 3.13 on arm64 Linux. Skipped when it exists."""
    site = BUILD / "site"
    if site.exists():
        return site
    partial = BUILD / "site.partial"  # renamed only when uv finishes, so a failed build is not taken for a good one
    shutil.rmtree(partial, ignore_errors=True)
    BUILD.mkdir(parents=True, exist_ok=True)
    subprocess.run(["uv", "pip", "install", "--quiet", "--no-compile", "--only-binary", ":all:",
                    "--python-platform", "aarch64-manylinux2014", "--python-version", "3.13",
                    "--target", str(partial), "-r", str(config.REPO / "agents" / "requirements.txt")],
                   check=True, env={**os.environ, "UV_NO_CONFIG": "1"})
    partial.rename(site)
    return site


def _files(root: Path) -> dict[str, Path]:
    return {f.relative_to(root).as_posix(): f for f in sorted(root.rglob("*"))
            if f.is_file() and "__pycache__" not in f.relative_to(root).parts}


def package(agent: str, site: Path) -> Path:
    """build/<agent>.zip: the site and agents/<agent>/ side by side at the top of the zip, without __pycache__."""
    files = {**_files(site), **_files(config.REPO / "agents" / agent)}
    out = BUILD / f"{agent}.zip"
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(files):
            z.write(files[name], name)
    return out
