"""Write the repo and video addresses into the web deck, both READMEs and links.json.

    python3 scripts/set_links.py [--repo URL] [--video URL]

--repo sets the repository link on the deck's last slide (#repo-link); the READMEs do not hold it. --video sets the
video link in both READMEs (the language row and the poster) and puts the YouTube player on the deck's video slide.
Both are kept in links.json. YouTube's Share link (https://youtu.be/<id>?si=...) or a watch link is accepted and
written as https://youtu.be/<id>.

Only the addresses given are changed; the others in links.json stay. Every file is computed first: when a marker
block or a deck element is missing, nothing is written. The deck's own address is never written to the repo's files
(it goes into the repo's About). Standard library only.

Exit status: 0 written, 2 an address of the wrong form, 3 a marker block or a deck element is missing.
"""
import argparse
import json
import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

REPO = Path(__file__).resolve().parent.parent

REPO_ADDRESS = re.compile(r"https://github\.com/[\w.-]+/[\w.-]+")       # whole string (fullmatch)
YOUTUBE_ID = re.compile(r"[A-Za-z0-9_-]{11}")
YOUTUBE_FORMS = "https://youtu.be/<id> or https://www.youtube.com/watch?v=<id>"
IFRAME = ('<iframe src="https://www.youtube.com/embed/{id}" title="에이전트 텔레메트리 데모 영상" '
          'referrerpolicy="strict-origin-when-cross-origin" allow="accelerometer; autoplay; clipboard-write; '
          'encrypted-media; gyroscope; picture-in-picture; web-share" allowfullscreen></iframe>')
LABELS = {
    "README.md": ("한국어 | [English](README.en.md) | 웹 덱: 이 리포의 About에 있는 링크", "영상 (YouTube)"),
    "README.en.md": ("[한국어](README.md) | English | Web deck: the link in this repo's About", "Video (YouTube)"),
}
DECK = "deck/web/index.html"
POSTER = re.compile(r"!\[[^\]]*\]\([^)]*\)")      # the picture inside the video block, whatever link wraps it
PLAYER = re.compile(r'(<div id="player">).*?(</div>)', re.S)
REPO_LINK = re.compile(r'<a id="repo-link"(?: href="[^"]*")?>')


class Missing(Exception):
    """A marker block or a deck element is not where it should be; the message names the file and the part."""


def youtube_id(url: str) -> str | None:
    """The 11-character id of https://youtu.be/<id> or https://www.youtube.com/watch?v=<id>; other query parameters
    (si, t, feature, ...) are allowed. Shorts, live and m.youtube.com links are not."""
    if re.search(r"\s", url):
        return None
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.fragment:
        return None
    query = parse_qs(parts.query, keep_blank_values=True)
    if parts.netloc == "youtu.be":
        candidate = parts.path[1:]
    elif parts.netloc == "www.youtube.com" and parts.path == "/watch" and len(query.get("v", [])) == 1:
        candidate = query["v"][0]
    else:
        return None
    return candidate if YOUTUBE_ID.fullmatch(candidate) else None


def _set_block(text: str, file: str, name: str, body: str) -> str:
    start, end = f"<!-- {name}:start -->\n", f"<!-- {name}:end -->"
    if text.count(start) != 1 or text.count(end) != 1 or text.index(start) > text.index(end):
        raise Missing(f"{file}: no single {start.strip()} ... {end} block")
    head, rest = text.split(start, 1)
    return head + start + body + "\n" + end + rest.split(end, 1)[1]


def _readme(text: str, name: str, links: dict) -> str:
    row, video_label = LABELS[name]
    if links["video"]:
        row += f" | [{video_label}]({links['video']})"
    text = _set_block(text, name, "links", row)
    _set_block(text, name, "video", "")                 # the block is there once before its poster is looked for
    poster = POSTER.search(text.split("<!-- video:start -->", 1)[1].split("<!-- video:end -->", 1)[0])
    if not poster:
        raise Missing(f"{name}: no poster picture inside the video block")
    video = f"[{poster.group(0)}]({links['video']})\n{links['video']}" if links["video"] else poster.group(0)
    return _set_block(text, name, "video", video)


def _deck(text: str, links: dict) -> str:
    for pattern, what in ((PLAYER, '<div id="player">'), (REPO_LINK, '<a id="repo-link">')):
        if len(pattern.findall(text)) != 1:
            raise Missing(f"{DECK}: no single {what} element")
    if links["repo"]:
        text = REPO_LINK.sub(lambda m: f'<a id="repo-link" href="{links["repo"]}">', text)
    if links["video"]:
        iframe = IFRAME.format(id=youtube_id(links["video"]))
        text = PLAYER.sub(lambda m: m.group(1) + iframe + m.group(2), text)
    return text


def render(root: Path, links: dict) -> list[str]:
    """Compute the two READMEs and the deck, then write them. Raises Missing, with nothing written, when a part is
    not found. Returns the files written."""
    if links["video"] and youtube_id(links["video"]) is None:
        raise Missing(f"links.json: the video address is not of the form {YOUTUBE_FORMS}")
    texts = {name: _readme((root / name).read_text(), name, links) for name in LABELS}
    texts[DECK] = _deck((root / DECK).read_text(), links)
    for name, text in texts.items():
        (root / name).write_text(text)
    return list(texts)


def main(argv: list[str] | None = None, root: Path = REPO) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for key in ("repo", "video"):
        parser.add_argument(f"--{key}")
    given = {k: v for k, v in vars(parser.parse_args(argv)).items() if v is not None}
    if "repo" in given and not REPO_ADDRESS.fullmatch(given["repo"]):
        print(f"--repo: not an address of the form https://github.com/<owner>/<repo>: {given['repo']!r}")
        return 2
    if "video" in given:
        vid = youtube_id(given["video"])
        if vid is None:
            print(f"--video: not a YouTube address of the form {YOUTUBE_FORMS}: {given['video']!r}")
            return 2
        given["video"] = f"https://youtu.be/{vid}"
    path = root / "links.json"
    links = {**{"repo": "", "video": ""}, **{k: v for k, v in json.loads(path.read_text()).items() if k in ("repo", "video")}, **given}
    try:
        written = render(root, links)
    except Missing as e:
        print(f"nothing written: {e}")
        return 3
    path.write_text(json.dumps(links) + "\n")
    print("wrote " + ", ".join(["links.json", *written]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
