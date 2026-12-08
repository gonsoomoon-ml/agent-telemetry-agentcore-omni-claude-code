"""The files a reader outside sees first: two READMEs of the same shape and numbers, what `deploy` creates, the marker
blocks scripts/set_links.py rewrites, the license, the ignore file, the English figure, and no private values."""
import json
import re
import struct
from pathlib import Path

import pytest

from telemetry_demo import config, stats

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


def measured() -> tuple[dict, dict]:
    return tuple(json.loads((REPO / f"measurements/{x}.json").read_text()) for x in ("before", "after"))


def test_the_results_tables_hold_every_measured_median():
    """Each row of both tables, as written, from the medians in measurements/ (a re-measure fails here until the
    READMEs say the new numbers)."""
    b, a = (f["median"] for f in measured())
    rows = {
        KO: [("트레이스 길이", "{:.1f}초", "trace_seconds"), ("총 토큰", "{:,}", "total_tokens"), ("모델 호출", "{}번", "llm_calls"),
             ("도구 호출", "{}번", "tool_calls"), ("코드 에이전트 입력 토큰", "{:,}", "code_input_tokens")],
        EN: [("Trace duration", "{:.1f} s", "trace_seconds"), ("Total tokens", "{:,}", "total_tokens"), ("Model calls", "{}", "llm_calls"),
             ("Tool calls", "{}", "tool_calls"), ("Code agent input tokens", "{:,}", "code_input_tokens")],
    }
    for path, table in rows.items():
        text = path.read_text()
        for label, fmt, k in table:
            cast = float if k == "trace_seconds" else int
            row = f"| {label} | {fmt.format(cast(b[k]))} | {fmt.format(cast(a[k]))} |"
            assert row in text, (path.name, row)


def test_the_factor_runs_and_date_come_from_the_files():
    before, after = measured()
    b, a = before["median"], after["median"]
    factor, runs, day = f"{b['total_tokens'] / a['total_tokens']:.1f}", int(b["runs"]), before["at"][:10]
    assert int(a["runs"]) == runs and after["at"][:10] == day
    ko, en = KO.read_text(), EN.read_text()
    assert f"총 토큰은 {factor}배 차이입니다" in ko and f"Total tokens differ by a factor of {factor}." in en
    assert f"각각 새 세션으로 {runs}번 실행하고" in ko and f"({day}, `us-west-2`)" in ko
    assert f"run {runs} times before the fix and {runs} times after it" in en and f"({day}, `us-west-2`)" in en


def test_the_cost_part_is_computed_from_the_runs():
    """Input and output tokens are the medians of the runs' traces; the dollars are those medians at the list price the
    README states (the price itself is not in the measurement files), to two significant figures."""
    ko, en = KO.read_text(), EN.read_text()
    price_in, price_out = map(int, re.search(r"입력 100만 토큰당 (\d+)달러, 출력 100만 토큰당 (\d+)달러", ko).groups())
    assert f"${price_in} per million input tokens and ${price_out} per million output tokens" in en
    cost = {}
    for label, f, ko_label, en_label in zip(("before", "after"), measured(), ("수정 전", "수정 후"), ("Before the fix", "After the fix")):
        tin = int(stats.median([r["trace"]["input_tokens"] for r in f["runs"]]))
        tout = int(stats.median([r["trace"]["output_tokens"] for r in f["runs"]]))
        cost[label] = (tin * price_in + tout * price_out) / 1e6
        assert f"| {ko_label} | {tin:,} | {tout:,} | 약 {cost[label]:.2g}달러 |" in ko, label
        assert f"| {en_label} | {tin:,} | {tout:,} | about ${cost[label]:.2g} |" in en, label
        if label == "before":
            runs, seconds, read = int(f["median"]["runs"]), f["median"]["trace_seconds"], round(tin, -4)
    assert seconds < 60                                    # "1분 안에" / "in under a minute"
    assert f"기본값인 {runs}번은 수정 전 상태에서 약 {round(runs * cost['before'])}달러" in ko
    assert f"The default of {runs} runs costs about ${round(runs * cost['before'])} before the fix" in en
    assert f"모델 비용이 약 {round((runs + 1) * cost['before'])}달러" in ko and f"model cost is about ${round((runs + 1) * cost['before'])}." in en
    assert f"{runs + 1}번(`invoke.py --all`에서 1번, `measure.py run`에서 {runs}번)" in ko
    assert f"{runs + 1} times in the state before the fix (once from `invoke.py --all` and {runs} times" in en
    assert f"입력 토큰 약 {read // 10000}만 개" in ko and f"about {read:,} input tokens" in en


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
    if not (REPO / "demo_video").exists():
        pytest.skip("no demo_video folder in this checkout")
    assert png_size(REPO / "demo_video/assets/architecture-en.png") == (1920, 1080)
    svg = (REPO / "demo_video/assets/architecture-en.svg").read_text()
    labels = ("Document", "agent", "Code agent", "Query spans", "Deploy fix")      # Document agent is drawn on two lines
    assert all(f">{w}</text>" in svg for w in labels) and not re.search("[가-힣]", svg)


def test_license_and_links_file():
    assert "MIT No Attribution" in (REPO / "LICENSE").read_text()
    links = json.loads((REPO / "links.json").read_text())      # addresses are filled in by scripts/set_links.py
    assert set(links) == {"repo", "video"} and all(isinstance(v, str) for v in links.values())


def test_readme_pictures_and_relative_links_exist():
    gone = not (REPO / "demo_video").exists()           # a checkout without the video folder: its pictures go with it
    for p in (KO, EN):
        for target in re.findall(r"\]\((?!https?://|#)([^)#]+)", p.read_text()):
            if gone and target.startswith("demo_video/"):
                continue
            assert (REPO / target).exists(), f"{p.name}: {target}"
