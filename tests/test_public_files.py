"""The files a reader outside sees first: two READMEs of the same shape and numbers, what `deploy` creates, the marker
blocks scripts/set_links.py rewrites, the license, the ignore file, the English figure, and no private values."""
import json
import re
import struct
from pathlib import Path

from telemetry_demo import config

REPO = Path(__file__).resolve().parents[1]
KO, EN = REPO / "README.md", REPO / "README.en.md"
BOX = re.compile("[─-╿]")                      # box-drawing characters: a fenced block holding them is a figure


def png_size(path: Path) -> tuple[int, int]:
    """Width and height from the PNG header (the IHDR chunk right after the 8-byte signature)."""
    head = path.read_bytes()[:24]
    assert head[:8] == b"\x89PNG\r\n\x1a\n", path.name
    return struct.unpack(">II", head[16:24])


def commands(text: str) -> list[str]:
    """Lines inside fenced blocks, without comment lines and without anything after " #". A block drawn with
    box characters is a figure, not commands."""
    out, block, inside = [], [], False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            if inside and not any(BOX.search(l) for l in block):
                out += block
            block, inside = [], not inside
            continue
        if inside:
            line = line.split(" #")[0].strip()
            if line and not line.startswith("#"):
                block.append(line)
    return out


def test_both_readmes_have_the_same_shape():
    ko, en = KO.read_text(), EN.read_text()
    heads = lambda t: [l for l in t.splitlines() if l.startswith("## ")]  # noqa: E731
    assert len(heads(ko)) == len(heads(en)) and commands(ko) == commands(en)
    assert len(commands(ko)) >= 15                         # the commands were found, not two empty lists


def test_english_readme_keeps_korean_to_the_language_row_and_the_local_question():
    korean = [l for l in EN.read_text().splitlines() if re.search("[가-힣]", l)]
    assert len(korean) == 2
    assert korean[0].startswith("[한국어](README.md) | English")      # the row grows when the video address is set
    assert "scripts/run_local.py" in korean[1] and korean[1] in KO.read_text()      # the demo's Korean question, as verified


def test_both_readmes_say_the_measured_medians():
    for label in ("before", "after"):
        m = json.loads((REPO / f"measurements/{label}.json").read_text())["median"]
        for text in (KO.read_text(), EN.read_text()):
            assert f"{m['trace_seconds']:.1f}" in text and f"{m['total_tokens']:,}" in text


def test_readmes_name_what_deploy_creates():
    names = [config.BUCKET_PREFIX, config.ALERT_NAME] + [f(a) for f in (config.runtime_name, config.role_name) for a in config.AGENTS]
    assert all(n in t for n in names for t in (KO.read_text(), EN.read_text()))


def test_marker_blocks_are_there_once():
    for t in (KO.read_text(), EN.read_text()):
        for m in ("links", "video"):
            assert t.count(f"<!-- {m}:start -->") == 1 == t.count(f"<!-- {m}:end -->")


def test_public_files_hold_no_private_values():
    for p in (KO, EN, REPO / "LICENSE", REPO / "links.json"):
        t = p.read_text().replace("123456789012", "").replace("234567890123", "")
        assert not re.search(r"\d{12}|\d{4}-\d{4}-\d{4}|/home/|[\w.+-]+@[\w-]+\.\w+|AKIA|ASIA", t), p.name


def test_ignore_file_covers_the_work_folders():
    lines = (REPO / ".gitignore").read_text().splitlines()
    assert all(x in lines for x in (".worktrees/", ".superpowers/", "deck/web/video/", "deck/out/"))


def test_the_english_figure_is_there():
    assert png_size(REPO / "demo_video/assets/architecture-en.png") == (1920, 1080)
    svg = (REPO / "demo_video/assets/architecture-en.svg").read_text()
    labels = ("Document", "agent", "Code agent", "Query spans", "Deploy fix")      # Document agent is drawn on two lines
    assert all(f">{w}</text>" in svg for w in labels) and not re.search("[가-힣]", svg)


def test_license_and_links_file():
    assert "MIT No Attribution" in (REPO / "LICENSE").read_text()
    links = json.loads((REPO / "links.json").read_text())      # addresses are filled in by scripts/set_links.py
    assert set(links) == {"repo", "video"} and all(isinstance(v, str) for v in links.values())


def test_readme_pictures_and_relative_links_exist():
    for p in (KO, EN):
        for target in re.findall(r"\]\((?!https?://|#)([^)#]+)", p.read_text()):
            assert (REPO / target).exists(), f"{p.name}: {target}"
