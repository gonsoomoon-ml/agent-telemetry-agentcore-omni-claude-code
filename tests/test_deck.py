"""The web deck (deck/web/index.html): five slides in order, the measured medians on the results slide only, copies
that match their sources, the hooks scripts/set_links.py rewrites, no private values, and a publish script that masks
its output and stops without the deck-web skill folder."""
import json
import os
import re
import subprocess
from pathlib import Path

import pytest

from telemetry_demo import config

REPO = Path(__file__).resolve().parents[1]
DECK = REPO / "deck/web/index.html"
if not DECK.exists():
    pytest.skip("deck/web/index.html is not built", allow_module_level=True)
HTML = DECK.read_text(encoding="utf-8")
TITLES = ["제목", "구성", "영상", "결과", "시작하기"]


def slides(html: str) -> list[str]:
    """The text of each <section class="slide…"> in order, notes and footnotes included, tags removed."""
    parts = re.findall(r'<section class="slide[^"]*"[^>]*>(.*?)</section>', html, flags=re.S)
    return [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", p)) for p in parts]


def test_five_slides_in_order():
    assert re.findall(r'<section class="slide[^"]*" data-title="([^"]+)"', HTML) == TITLES


def test_the_results_slide_says_the_measured_medians():
    b, a = (json.loads((REPO / f"measurements/{x}.json").read_text())["median"] for x in ("before", "after"))
    s = slides(HTML)[3]
    for m in (b, a):
        assert f"{m['trace_seconds']:.1f}" in s and f"{m['total_tokens']:,}" in s and str(int(m["tool_calls"])) in s
    assert f"{round((b['total_tokens'] - a['total_tokens']) / b['total_tokens'] * 100)}%" in s and f"{int(b['runs'])}번" in s


def medians():
    return [json.loads((REPO / f"measurements/{x}.json").read_text()) for x in ("before", "after")]


def test_each_table_row_holds_its_own_values():
    """The row's text as the slide reads it (label, before, after, change), so a "4" elsewhere on the slide cannot pass."""
    (b, a), s = [f["median"] for f in medians()], slides(HTML)[3]
    rows = {"걸린 시간(초)": ("trace_seconds", "{:.1f}"), "총 토큰": ("total_tokens", "{:,}"), "도구 호출": ("tool_calls", "{:d}")}
    for label, (k, fmt) in rows.items():
        cast = (lambda v: int(v)) if k != "trace_seconds" else float
        row = f"{label} {fmt.format(cast(b[k]))} {fmt.format(cast(a[k]))} {round((b[k] - a[k]) / b[k] * 100)}% 감소"
        assert row in s, row


def test_the_footnote_says_the_runs_and_the_date():
    before, after = medians()
    s = slides(HTML)[3]
    assert int(after["median"]["runs"]) == int(before["median"]["runs"])
    assert f"각각 {int(before['median']['runs'])}번" in s and before["at"][:10] in s and after["at"][:10] == before["at"][:10]


def test_numbers_stay_on_the_results_slide():
    """Seconds and tokens, before and after. The tool-call counts (39, 4) are too short to look for on other slides."""
    values = [v for m in (f["median"] for f in medians()) for v in (f"{m['trace_seconds']:.1f}", f"{m['total_tokens']:,}")]
    for i, s in enumerate(slides(HTML)):
        if i != 3:
            assert not [v for v in values if v in s], (i + 1, [v for v in values if v in s])


def test_the_copies_match_their_sources():
    for name, src in (("architecture-ko.png", "demo_video/assets/architecture-ko.png"), ("poster.png", "demo_video/poster.png")):
        assert (REPO / "deck/web" / name).read_bytes() == (REPO / src).read_bytes()


def test_the_player_and_the_repo_link_can_be_found():
    player = re.search(r'<div id="player">(.*?)</div>', HTML, re.S).group(1)
    assert HTML.count('id="player"') == 1 and HTML.count('id="repo-link"') == 1
    assert ('<video' in player and 'poster="poster.png"' in player) or \
        ('<iframe' in player and 'referrerpolicy="strict-origin-when-cross-origin"' in player)


def test_the_deck_holds_no_private_values():
    for p in ("deck/web/index.html", "deck/content.md", "deck/README.md", "deck/publish.sh"):
        assert not re.search(r"\d{12}|\d{4}-\d{4}-\d{4}|/home/|[\w.+-]+@[\w-]+\.\w+|\.app\.aws|AKIA|ASIA", (REPO / p).read_text()), p


def test_publish_masks_its_output_and_owns_its_bucket():
    sh = (REPO / "deck/publish.sh").read_text()
    assert "SITE=agenttelemetry-deck" in sh and "[0-9]{12}" in sh and "<ACCOUNT>" in sh and "set -euo pipefail" in sh
    assert not "agenttelemetry-deck-".startswith(config.BUCKET_PREFIX)
    assert subprocess.run(["bash", "-n", str(REPO / "deck/publish.sh")]).returncode == 0
    upload, invalidate = sh.index("aws s3 cp"), sh.index('create-invalidation --distribution-id "$DIST" --paths "/video/*"')
    assert upload < invalidate                 # the videos are invalidated after they are uploaded


def test_publish_takes_a_relative_skill_folder():
    sh = (REPO / "deck/publish.sh").read_text()
    assert sh.index('DECK_WEB=$(cd "$DECK_WEB" && pwd)') < sh.index('cd "$(dirname "$0")/.."')
    r = subprocess.run(["bash", str(REPO / "deck/publish.sh")], env={"PATH": os.environ["PATH"], "DECK_WEB": "no-such-folder"},
                       capture_output=True, text=True)
    assert r.returncode == 2 and "DECK_WEB" in (r.stdout + r.stderr)


def test_publish_stops_without_the_skill_folder():
    r = subprocess.run(["bash", str(REPO / "deck/publish.sh")], env={"PATH": os.environ["PATH"]}, capture_output=True, text=True)
    assert r.returncode == 2 and "DECK_WEB" in (r.stdout + r.stderr)


def test_every_change_is_computed_from_the_files():
    b, a = (json.loads((REPO / f"measurements/{x}.json").read_text())["median"] for x in ("before", "after"))
    s = slides(HTML)[3]
    for k in ("trace_seconds", "total_tokens", "tool_calls"):
        assert f"{round((b[k] - a[k]) / b[k] * 100)}% 감소" in s, k
