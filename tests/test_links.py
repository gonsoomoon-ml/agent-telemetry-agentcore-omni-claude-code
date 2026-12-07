import json
import re
import shutil
from pathlib import Path

import pytest

from scripts import set_links

REPO = Path(__file__).resolve().parent.parent
FILES = ("README.md", "README.en.md", "links.json", "deck/web/index.html")
REPO_URL, VIDEO = "https://github.com/example/agent-telemetry-agentcore-omni-claude-code", "https://youtu.be/abcdefghijk"

# The deck's <video> as the deck has it with no video address; update it when the tag in deck/web/index.html changes.
VIDEO_TAG = ('<video controls preload="metadata" poster="poster.png"><source src="video/agent-telemetry-main-ko-voice.mp4" type="video/mp4">'
             '<track kind="subtitles" srclang="ko" label="한국어" src="video/agent-telemetry-main-ko-voice.vtt" default></video>')


@pytest.fixture
def root(tmp_path):
    """The four files in the "no address" state, whatever state the repo's own files are in."""
    for name in FILES:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / name, tmp_path / name)
    empty = {"repo": "", "video": ""}
    set_links.render(tmp_path, empty)
    (tmp_path / "links.json").write_text(json.dumps(empty) + "\n")
    deck = tmp_path / "deck/web/index.html"
    html = re.sub(r'<a id="repo-link" href="[^"]*">', '<a id="repo-link">', deck.read_text())
    deck.write_text(re.sub(r'(<div id="player">)<iframe.*?</iframe>', lambda m: m.group(1) + VIDEO_TAG, html, flags=re.S))
    return tmp_path


def block(text: str, name: str) -> str:
    return text.split(f"<!-- {name}:start -->")[1].split(f"<!-- {name}:end -->")[0]


def snapshot(root: Path) -> dict:
    return {name: (root / name).read_bytes() for name in FILES}


def test_repo_first_then_video(root):
    assert set_links.main(["--repo", REPO_URL], root=root) == 0
    ko = (root / "README.md").read_text()
    assert "웹 덱: 이 리포의 About에 있는 링크" in block(ko, "links") and "YouTube" not in block(ko, "links") and "](http" not in block(ko, "video")
    html = (root / "deck/web/index.html").read_text()
    assert f'id="repo-link" href="{REPO_URL}"' in html and "<video" in html and "<iframe" not in html
    assert set_links.main(["--video", VIDEO], root=root) == 0
    ko, html = (root / "README.md").read_text(), (root / "deck/web/index.html").read_text()
    assert f"[영상 (YouTube)]({VIDEO})" in block(ko, "links") and f"({VIDEO})" in block(ko, "video") and f'href="{REPO_URL}"' in html
    assert "youtube.com/embed/abcdefghijk" in html and 'referrerpolicy="strict-origin-when-cross-origin"' in html and "<video" not in html
    en = (root / "README.en.md").read_text()
    assert "Web deck: the link in this repo's About" in block(en, "links") and f"[Video (YouTube)]({VIDEO})" in block(en, "links")


def test_no_address_changes_nothing(root):
    before = snapshot(root)
    set_links.render(root, {"repo": "", "video": ""})
    assert snapshot(root) == before


def test_only_the_blocks_and_the_two_elements_change(root):
    before = snapshot(root)
    set_links.main(["--repo", REPO_URL, "--video", VIDEO], root=root)
    for name in ("README.md", "README.en.md"):
        old, new = before[name].decode(), (root / name).read_text()
        for m in ("links", "video"):
            old, new = old.replace(block(old, m), ""), new.replace(block(new, m), "")
        assert old == new


def test_running_twice_changes_nothing(root):
    set_links.main(["--repo", REPO_URL], root=root)
    first = snapshot(root)
    set_links.main(["--repo", REPO_URL], root=root)
    assert snapshot(root) == first


@pytest.mark.parametrize("args", [["--video", "https://example.com/v.mp4"], ["--repo", "http://github.com/a/b"], ["--repo", "https://gitlab.com/a/b"]])
def test_a_bad_address_writes_nothing(root, args, capsys):
    before = snapshot(root)
    assert set_links.main(args, root=root) == 2 and snapshot(root) == before
    out = capsys.readouterr().out.strip().splitlines()
    assert len(out) == 1 and out[0].startswith(args[0] + ":")


def test_no_deck_address_in_the_files():
    for p in ("README.md", "README.en.md", "links.json", "deck/web/index.html", "deck/README.md", "deck/content.md", "tests/test_links.py"):
        assert not re.search(r"[a-z0-9]+\.cloudfront\.net", (REPO / p).read_text()), p
    assert set(json.loads((REPO / "links.json").read_text())) == {"repo", "video"}


def test_youtube_id():
    assert set_links.youtube_id("https://www.youtube.com/watch?v=abcdefghijk") == "abcdefghijk" and set_links.youtube_id("https://youtu.be/") is None
