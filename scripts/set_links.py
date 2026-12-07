"""Write the repo and video addresses into both READMEs and the web deck.

    python3 scripts/set_links.py [--repo URL] [--video URL]

Only the addresses given are changed; the others in links.json stay. The deck's own address is never written
to the repo's files (it goes into the repo's About). Standard library only.
"""
import argparse
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

REPO_ADDRESS = re.compile(r"^https://github\.com/[\w.-]+/[\w.-]+$")
YOUTUBE = (re.compile(r"^https://youtu\.be/([\w-]+)$"), re.compile(r"^https://www\.youtube\.com/watch\?v=([\w-]+)$"))
IFRAME = ('<iframe src="https://www.youtube.com/embed/{id}" title="에이전트 텔레메트리 데모 영상" '
          'referrerpolicy="strict-origin-when-cross-origin" allow="accelerometer; autoplay; clipboard-write; '
          'encrypted-media; gyroscope; picture-in-picture; web-share" allowfullscreen></iframe>')
LABELS = {
    "README.md": ("한국어 | [English](README.en.md) | 웹 덱: 이 리포의 About에 있는 링크", "영상 (YouTube)"),
    "README.en.md": ("[한국어](README.md) | English | Web deck: the link in this repo's About", "Video (YouTube)"),
}
POSTER = re.compile(r"!\[[^\]]*\]\([^)]*\)")      # the picture inside the video block, whatever link wraps it


def youtube_id(url: str) -> str | None:
    for pattern in YOUTUBE:
        match = pattern.match(url)
        if match:
            return match.group(1)
    return None


def _set_block(text: str, name: str, body: str) -> str:
    start, end = f"<!-- {name}:start -->\n", f"<!-- {name}:end -->"
    head, rest = text.split(start, 1)
    return head + start + body + "\n" + end + rest.split(end, 1)[1]


def _readme(text: str, name: str, links: dict) -> str:
    row, video_label = LABELS[name]
    if links["video"]:
        row += f" | [{video_label}]({links['video']})"
    poster = POSTER.search(text.split("<!-- video:start -->")[1]).group(0)
    video = f"[{poster}]({links['video']})\n{links['video']}" if links["video"] else poster
    return _set_block(_set_block(text, "links", row), "video", video)


def _deck(text: str, links: dict) -> str:
    if links["repo"]:
        text = re.sub(r'<a id="repo-link"(?: href="[^"]*")?>', lambda m: f'<a id="repo-link" href="{links["repo"]}">', text)
    if links["video"]:
        iframe = IFRAME.format(id=youtube_id(links["video"]))
        text = re.sub(r'(<div id="player">).*?(</div>)', lambda m: m.group(1) + iframe + m.group(2), text, flags=re.S)
    return text


def render(root: Path, links: dict) -> None:
    for name in LABELS:
        path = root / name
        path.write_text(_readme(path.read_text(), name, links))
    deck = root / "deck/web/index.html"
    deck.write_text(_deck(deck.read_text(), links))


def main(argv: list[str] | None = None, root: Path = REPO) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for key in ("repo", "video"):
        parser.add_argument(f"--{key}")
    given = {k: v for k, v in vars(parser.parse_args(argv)).items() if v is not None}
    for key, value in given.items():
        ok = youtube_id(value) is not None if key == "video" else REPO_ADDRESS.match(value)
        if not ok:
            print(f"--{key}: not an address of the expected form: {value}")
            return 2
    path = root / "links.json"
    links = {**{"repo": "", "video": ""}, **{k: v for k, v in json.loads(path.read_text()).items() if k in ("repo", "video")}, **given}
    render(root, links)
    path.write_text(json.dumps(links) + "\n")
    print("wrote links.json, README.md, README.en.md, deck/web/index.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
