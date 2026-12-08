"""The web deck (deck/web/index.html): five slides in order, the measured medians on the results slide only, copies
that match their sources, the hooks scripts/set_links.py rewrites, no private values, and a publish script that masks
its output and stops without the deck-web skill folder."""
import json
import os
import re
import shutil
import subprocess
import sys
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
        assert f"{m['trace_seconds']:.1f}" in s and f"{m['total_tokens']:,}" in s      # tool calls: the row test below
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
    if not (REPO / "demo_video").exists():
        pytest.skip("no demo_video folder in this checkout")
    for name, src in (("architecture-ko.png", "demo_video/assets/architecture-ko.png"), ("poster.png", "demo_video/poster.png")):
        assert (REPO / "deck/web" / name).read_bytes() == (REPO / src).read_bytes()


def test_the_player_and_the_repo_link_can_be_found():
    player = re.search(r'<div id="player">(.*?)</div>', HTML, re.S).group(1)
    assert not re.search(r"<track[^>]*\bdefault\b", player)      # the video has burned-in captions: the track starts off
    assert HTML.count('id="player"') == 1 and HTML.count('id="repo-link"') == 1
    assert ('<video' in player and 'poster="poster.png"' in player) or \
        ('<iframe' in player and 'referrerpolicy="strict-origin-when-cross-origin"' in player)


def test_the_deck_holds_no_private_values():
    for p in ("deck/web/index.html", "deck/content.md", "deck/README.md", "deck/publish.sh"):
        assert not re.search(r"\d{12}|\d{4}-\d{4}-\d{4}|/home/|[\w.+-]+@[\w-]+\.\w+|\.app\.aws|AKIA|ASIA", (REPO / p).read_text()), p


def test_publish_owns_its_bucket():
    sh = (REPO / "deck/publish.sh").read_text()
    assert "SITE=agenttelemetry-deck" in sh and "REGION=us-west-2" in sh and "set -euo pipefail" in sh
    assert not "agenttelemetry-deck-".startswith(config.BUCKET_PREFIX)
    assert subprocess.run(["bash", "-n", str(REPO / "deck/publish.sh")]).returncode == 0


# Stand-ins for the deck-web deploy script and the AWS CLI: each prints the stand-in account number on stdout and stderr,
# the way a bucket name or an AccessDenied message would, and fails when the test asks it to. No AWS is called.
STUB_DEPLOY = """#!/usr/bin/env bash
echo "deploy $*"
echo "creating bucket $1-123456789012 ($3)"
echo "AccessDenied: arn:aws:iam::123456789012:user/stand-in" >&2
[ -n "${STUB_DEPLOY_FAIL:-}" ] && exit 7
echo "URL  https://deck.example.com/   (3-5 min to propagate)"
"""
STUB_AWS = """#!/usr/bin/env bash
echo "$*" >> "$STUB_LOG"
echo "note for arn:aws:iam::123456789012:user/stand-in" >&2      # every call, also those inside $(...)
case "$1 $2" in
  "sts get-caller-identity") echo 123456789012 ;;
  "s3 cp") echo "upload: arn:aws:iam::123456789012:user/stand-in" >&2; [ -n "${STUB_AWS_FAIL:-}" ] && exit 254 ;;
  "cloudfront list-distributions") echo EDISTSTANDIN ;;
  "cloudfront create-invalidation") echo "IINVSTANDIN 123456789012"; echo "note 123456789012" >&2 ;;
esac
exit 0
"""


def publish(tmp_path, videos=(), html=HTML, **env):
    """Run a copy of deck/publish.sh in a scratch repo with the stubs; DECK_WEB is given relative to the working folder."""
    repo, skill, bin_ = tmp_path / "repo", tmp_path / "skill", tmp_path / "bin"
    for folder in (repo / "deck/web/video", skill / "scripts", bin_):
        folder.mkdir(parents=True, exist_ok=True)
    (repo / "deck/publish.sh").write_text((REPO / "deck/publish.sh").read_text())
    (repo / "deck/web/index.html").write_text(html)
    for name in videos:
        (repo / "deck/web/video" / name).write_bytes(b"stand-in")
    (skill / "scripts/deploy-s3-cloudfront.sh").write_text(STUB_DEPLOY)
    (bin_ / "aws").write_text(STUB_AWS)
    (bin_ / "aws").chmod(0o755)
    log = tmp_path / "aws.log"
    log.write_text("")
    r = subprocess.run(["bash", "repo/deck/publish.sh"], cwd=tmp_path, capture_output=True, text=True, timeout=60,
                       env={"PATH": f"{bin_}{os.pathsep}{os.environ['PATH']}", "DECK_WEB": "skill", "STUB_LOG": str(log), **env})
    return r, r.stdout + r.stderr, log.read_text().splitlines()


def test_publish_masks_everything_and_uploads_the_videos_before_their_invalidation(tmp_path):
    r, out, calls = publish(tmp_path, videos=("v.mp4", "v.vtt", "notes.txt"))
    assert r.returncode == 0, out
    assert not re.search(r"\d{12}", out) and "<ACCOUNT>" in out, out
    assert "URL  https://deck.example.com/" in out and "uploaded video/v.mp4" in out and "uploaded video/v.vtt" in out
    assert "deploy agenttelemetry-deck deck/web us-west-2" in out           # the relative skill folder was found after the cd
    cps = [c for c in calls if c.startswith("s3 cp")]
    assert len(cps) == 2 and "--content-type video/mp4" in cps[0] and "--content-type text/vtt" in cps[1]
    inval = [k for k, c in enumerate(calls) if c.startswith("cloudfront create-invalidation") and "/video/*" in c]
    assert inval and max(calls.index(c) for c in cps) < inval[0]           # the videos are invalidated after they are uploaded
    assert "warning" not in out


@pytest.mark.parametrize("case, env, status", [("the deploy script fails", {"STUB_DEPLOY_FAIL": "1"}, 7),
                                               ("an upload fails", {"STUB_AWS_FAIL": "1"}, 254)])
def test_publish_masks_a_failure_and_keeps_its_status(tmp_path, case, env, status):
    r, out, _ = publish(tmp_path, videos=("v.mp4",), **env)
    assert r.returncode == status, (case, out)
    assert not re.search(r"\d{12}", out) and "<ACCOUNT>" in out, (case, out)
    assert ("URL  https://deck.example.com/" in out) == (case == "an upload fails")


def test_publish_warns_when_the_player_has_no_file(tmp_path):
    r, out, calls = publish(tmp_path, html='<div id="player"><video controls></video></div>')
    assert r.returncode == 0 and "warning:" in out and "deck/web/video/" in out and calls == []
    r, out, _ = publish(tmp_path / "yt", html='<div id="player"><iframe src="x"></iframe></div>')
    assert r.returncode == 0 and "warning" not in out


def test_publish_stops_without_the_skill_folder():
    r = subprocess.run(["bash", str(REPO / "deck/publish.sh")], env={"PATH": os.environ["PATH"]}, capture_output=True, text=True)
    assert r.returncode == 2 and "DECK_WEB" in (r.stdout + r.stderr)


def test_every_change_is_computed_from_the_files():
    b, a = (json.loads((REPO / f"measurements/{x}.json").read_text())["median"] for x in ("before", "after"))
    s = slides(HTML)[3]
    for k in ("trace_seconds", "total_tokens", "tool_calls"):
        assert f"{round((b[k] - a[k]) / b[k] * 100)}% 감소" in s, k


# The player test drives the deck in headless Chromium. Python Playwright may live outside this project's environment
# (it is not a dependency): the check runs in the first of this Python and the python3 programs on PATH (in PATH
# order; `uv run` puts the project's own first) that can import it.
PLAYER_CHECK = r"""
import json, sys
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    try:
        browser = p.chromium.launch()
    except Exception as e:
        print(json.dumps({"skip": "Playwright's Chromium does not start: " + str(e).strip().splitlines()[0]}))
        raise SystemExit(0)
    page = browser.new_page(viewport={"width": 1400, "height": 900})
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith("file:") else r.abort())   # nothing leaves the machine
    page.add_init_script("window.__paused = []; HTMLMediaElement.prototype.pause = function () {"
                         " var s = this.closest('.slide'); window.__paused.push(s ? s.dataset.title : ''); };")
    active = lambda: page.evaluate("document.querySelector('.slide.active').dataset.title")
    page.goto(sys.argv[1] + "#3")
    out = {"start": active()}
    page.click("#next")
    out["after_next"], out["paused"] = active(), page.evaluate("window.__paused")
    page.click("#prev")
    out["back"] = active()
    page.focus("video")
    page.keyboard.press("Space")
    out["after_space"] = active()
    browser.close()
print(json.dumps(out))
"""


def python_with_playwright() -> str:
    on_path = (shutil.which("python3", path=d) for d in os.environ.get("PATH", "").split(os.pathsep) if d)
    for py in dict.fromkeys(p for p in (sys.executable, *on_path) if p):
        if subprocess.run([py, "-c", "import playwright.sync_api"], capture_output=True).returncode == 0:
            return py
    pytest.skip("needs Python Playwright and its Chromium (pip install playwright; playwright install chromium)")


def test_leaving_the_video_slide_pauses_the_video_and_space_stays_with_the_player(tmp_path):
    if "<video" not in HTML:
        pytest.skip("the deck holds the YouTube player, not the <video>")
    py = python_with_playwright()
    (tmp_path / "index.html").write_text(HTML, encoding="utf-8")
    r = subprocess.run([py, "-c", PLAYER_CHECK, (tmp_path / "index.html").as_uri()], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    seen = json.loads(r.stdout.strip().splitlines()[-1])
    if "skip" in seen:
        pytest.skip(seen["skip"])
    assert seen["start"] == "영상" and seen["after_next"] == "결과" and seen["back"] == "영상", seen
    assert "영상" in seen["paused"], seen                  # 다음 paused slide 3's video
    assert seen["after_space"] == "영상", seen             # Space on the focused player is the player's key


# The video's names and chapters as demo_video/scripts/build.py makes them, read as text (nothing is imported). A
# stranger may delete demo_video/: then there is nothing to compare with.
BUILD = REPO / "demo_video/scripts/build.py"


def build_source() -> str:
    if not BUILD.exists():
        pytest.skip("no demo_video folder in this checkout")
    return BUILD.read_text(encoding="utf-8")


def test_the_deck_plays_the_reel_the_build_names():
    src = build_source()
    template = re.search(r'def reel_file\(reel: str, lang: str\) -> str:\s*return f"([^"]+)"', src).group(1)
    reel = re.search(r'^REELS = \{"(\w+)"', src, re.M).group(1)
    lang = re.search(r'^VOICES = \{"(\w+)"', src, re.M).group(1)
    assert 'f"{reel_file(reel, lang)}-voice{ext}"' in src                  # the narrated reel's .mp4 and .srt
    name = template.replace("{reel}", reel).replace("{lang}", lang) + "-voice"
    texts = [(REPO / "tests/test_links.py").read_text(), (REPO / "deck/README.md").read_text()]
    if "<video" in HTML:                                                    # set_links.py --video puts YouTube's player there
        texts.append(HTML)
        assert set(re.findall(r"video/([\w-]+)\.(?:mp4|vtt)", HTML)) == {name}
    for text in texts:
        assert f"video/{name}.mp4" in text and f"video/{name}.vtt" in text
    readme = (REPO / "deck/README.md").read_text()                          # the copy and the .vtt come from the build's files
    assert f"demo_video/out/reels/{name}.mp4" in readme and f"demo_video/out/reels/{name}.srt" in readme


def test_the_video_slide_lists_the_build_chapters():
    import ast
    chapters = ast.literal_eval(re.search(r"^CHAPTERS = (\{.*\})$", build_source(), re.M).group(1))
    note = re.search(r"<li>영상은 [^<]*</li>", slides_html()[2]).group(0)
    numbered = [v for k, v in sorted(chapters.items()) if k]                  # chapter 0 is the intro, not a numbered one
    assert note == f"<li>영상은 다섯 장입니다: {', '.join(numbered)}.</li>" and len(numbered) == 5


def slides_html() -> list[str]:
    return re.findall(r'<section class="slide[^"]*"[^>]*>(.*?)</section>', HTML, flags=re.S)
