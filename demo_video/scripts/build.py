#!/usr/bin/env python3
# Adapted from agent-hosting-hub (demo_video/scripts/build.py).
"""The demo video in one file: per take its pieces (a window of a raw take at one speed, with its captions); the
cards; the pictures of the architecture (FIGURES); the reel.

  python3 demo_video/scripts/build.py --check [--lang ko]    write the plugin's script files and check every text
  python3 demo_video/scripts/build.py [--lang ko]            the same, then cut the clips, the cards and the reel
  python3 demo_video/scripts/build.py --voice --check        the narrated reel's script files, lines and manifest
  python3 demo_video/scripts/build.py --voice                the same, then the voices, clips, reel and its checks

Every caption, card and figure text lives here under a language key. Before anything is written, each text is checked
against the video plugin's rules for captions (references/script.md of the plugin):
  - at most 45 characters; no em dash, middle dot or arrow (U+2014, U+00B7, U+2192); no speed label (a size such as
    "1920 x 1080" is not one) and no note about the recording;
  - a caption, a card's row and a chapter figure's title is one sentence in the 합니다 style (it ends in 니다);
  - a caption is anchored to a shot or a note of its take's camlog, never to raw seconds;
  - a chapter carries no more captions than its budget (BUDGET);
  - a reel names only takes, cards and figures defined here.
A text that breaks a rule stops the build (exit 2) with one line per text, and so does a key of a caption, a card or a
figure's texts that neither build reads (CAPTION_KEYS, CARD_KEYS, FIGURE_KEYS: a misspelled key would otherwise be
dropped without a word).
Without --check the build then needs the figures' pictures (demo_video/assets/<name>-<lang>.png; a missing one stops it
in one line), measures the takes and reads their camlogs: a piece whose window does not start before it ends or ends
beyond its take, a caption whose anchor the camlog does not hold or that falls outside its piece (or less than ROOM
seconds of the finished piece before its end), a caption whose "dur" runs into the next caption, and a caption with a
number that its take's screen did not show (out/raw/<take>.texts.txt, compared by the integer part) stop the build the
same way before anything is cut. Then it runs the plugin's edit_demo.py (clip, reel) and make_cards.py, found through
DEMO_VIDEO_PLUGIN (the plugin's scripts folder), with the Python that runs this file (make_cards.py needs Pillow). In a
reel the pieces of one take are joined with hard cuts; the edges between takes, cards and figures fade (0.4 s). A
figure is the plugin's picture segment: the intro's three steps one "steps" segment, a chapter's picture one "image"
segment. Everything is written under demo_video/out/ (git-ignored): scripts/<lang>/ and clips/<lang>/ (<take>.<n>, one
per piece), cards/<lang>/, reels/ (the manifests next to the reels).

--voice builds the same reel with a spoken narration, beside the silent one; the silent build never reads the
narration's fields. A caption may carry "say" (its narration), "box" (highlight boxes, as edit_demo.py takes them) with
"what" (one short phrase per box: what it points at), "box_delay", "box_dur" and "voice_at"; a card may carry "say"; a
figure's texts may carry "say" (the intro's steps a list, one sentence a step). READINGS gives the spoken form of an
on-screen name, so that the synthesizer gets Hangul only. Before anything is written, each narration is checked:
sentences in the 합니다 style (each ends in 니다.), none of the three characters a caption may not hold, no Latin letter
or digit left once READINGS is applied, on a piece, card or figure that a reel uses; so are a caption's values: a
"what" for each box, "box_delay", "box_dur" and "what" only beside a box, numbers of seconds, and a box given as
numbers, [x, y, w, h], inside the 1920x1080 frame (FRAME).
Then every piece with several captions is split, one caption per piece (a later caption's piece starts SPLIT_LEAD
seconds of the take before its anchor), each caption must still sit in its own piece, and a "voice_at" must lie in its
piece, not before its caption. A narrated caption is held to its piece's last frame (its boxes too, unless "box_dur"
ends them sooner); with "ends_early" (and "dur") its piece ends where the caption ended in the silent video, and the
rest of the window plays on as a piece without a caption, ROOM seconds at least each. Its voice starts VOICE_DELAY
seconds after the caption, a card's VOICE_DELAY seconds into the card; the reel holds a frame until the voice has
ended. Written under demo_video/out/: scripts/<lang>-voice/ and clips/<lang>-voice/ (<take>.<n>, numbered anew after
the split), voice/<lang>/ (lines.json, readings.json, the plugin's <name>.mp3 and voice.json),
reels/agent-telemetry-<reel>-<lang>-voice.json and .mp4 (and the plugin's .voice.json), reports/<reel>-<lang>-voice/
(texts.json, and the plugin's audit.json, boxes/ and review page). The cards are the silent build's pictures
(cards/<lang>/<name>.png), made only when one is missing (from voice/<lang>/cards.json). The plugin's voice step calls
Amazon Polly through the AWS CLI, in the region of the environment. edit_demo.py clip, make_cards.py, edit_demo.py
voice, then per reel edit_demo.py reel and check_demo.py audit, boxes and sheet are run in that order (a box the clip
step refuses stops the build before anything is synthesized); the reel and the audit get the thresholds VOICE_GAP,
VOICE_TAIL, LOUDNESS and VOICE_TOLERANCE, and a failed audit stops the build. Any other of these steps that fails stops
it too (exit 2): the plugin's own lines say why, and one line of the build names the step and its piece, cards or reel.
The build needs demo-video 1.8.0 or later ("steps" segments in a reel).
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "demo_video" / "out"
ASSETS = ROOT / "demo_video" / "assets"                 # the figures' pictures, <name>-<lang>.png
PLUGIN_URL = "https://github.com/gonsoomoon-ml/claude-extensions/tree/main/plugins/demo-video"

LIMIT = 45
BANNED = {"—": "an em dash", "·": "a middle dot", "→": "an arrow"}
# a number with 배속, 배 or x/× is a speed label, except a size such as "1920 x 1080" (x followed by a number)
SPEED = re.compile(r"\d+(\.\d+)?\s*(배속|배\b|[x×](?!\s*\d))|배속|빨리 감기|느리게 재생")
RECORDING = re.compile(r"녹화|촬영|재생 속도|이 영상에서는")
# a number as a caption or a screen writes it: digits, with thousands separators and decimals
NUMBER = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?")
CHAPTERS = {0: "도입", 1: "1. 실행", 2: "2. 알아챔", 3: "3. 추적", 4: "4. 원인과 수정", 5: "5. 확인"}
BUDGET = {0: 3, 1: 5, 2: 6, 3: 12, 4: 14, 5: 8}        # captions per chapter, all pieces of the chapter's takes together
CHAPTER_OF = {0: 0, 1: 1, 2: 2, 3: 3, 4: 3, 5: 4, 7: 5}  # a take's first digit -> its chapter
DEFAULT_SPEED = 1.25                                    # interactions
WAIT = 4                                                # a wait (a deployment, Claude Code at work)
ROOM = 2.0                                              # seconds of the finished piece a caption needs at least
VOICE_DELAY = 0.3                                       # seconds a narration starts after its caption (or into its card)
SPLIT_LEAD = 0.2                                        # seconds of the take a split piece starts before its caption
STEP_SECONDS = 4                                        # each picture of the intro's steps, before its voice's hold
STEP_DISSOLVE = 0.25                                    # seconds a step's picture dissolves in from the one before
SILENT_FIELDS = ("at", "text", "offset", "dur", "pos")  # what a caption passes on to the silent build
VOICED_FIELDS = SILENT_FIELDS + ("box", "box_delay", "box_dur")  # and to the voiced build (it holds a narrated caption)
CAPTION_KEYS = VOICED_FIELDS + ("what", "say", "voice_at", "ends_early")      # every key of a caption the builds read
CARD_KEYS = ("seconds", "kicker", "title", "rows", "accent", "say")           # every key of a card the builds read
FIGURE_KEYS = ("kicker", "title", "say")                # every key of a figure's texts in one language
VOICES = {"ko": ["--voice", "Seoyeon", "--engine", "generative", "--language", "ko-KR"]}     # Amazon Polly
# the narrated reels' thresholds, given to the plugin: its reel takes the first three, its audit the last two
VOICE_GAP = 0.6                                         # seconds of silence at least between two voices
VOICE_TAIL = 1.0                                        # seconds a reel runs on after its last voice
LOUDNESS = -16.0                                        # integrated loudness of the voices, LUFS
VOICE_TOLERANCE = 0.25                                  # seconds a voice may be heard early or late at either end
# the plugin's clip step, as the voiced build needs it to know where a caption ended in the silent video, when its box
# shows and where a box may lie: a caption shows CAPTION_LEAST seconds at least; a box anchored to a shot waits for the
# camera; a box given as numbers lies inside the frame
CAPTION_LEAST = 1.5                                     # seconds of the finished piece
CAMERA_MOVE = 1.4                                       # seconds of the take the camera takes to arrive on a shot
FRAME = (1920, 1080)                                    # the frame's width and height in pixels, every take's


def piece(raw: str, start: float, end: float, speed: float = DEFAULT_SPEED, ko: list | tuple = ()) -> dict:
    """A piece of a take: the window start..end (seconds of demo_video/out/raw/<raw>.webm, as its camlog counts them)
    at one speed, and its captions per language. A take is one or more pieces, joined in a reel with hard cuts."""
    return {"raw": raw, "start": start, "end": end, "speed": speed, "beats": {"ko": list(ko)}}


def beat(at: str, text: str, **opts) -> dict:
    """A caption (the plugin's beat): anchored to a camlog event, 'shot:<key>[#n]' or '<note kind>[#n]', plus an
    optional "offset" (seconds), "dur" (seconds of the finished piece) and "pos": "top" (edit_demo.py). For the voiced
    build only: "say" (the narration), "box" and "what" (the highlight boxes and, per box, what it points at),
    "box_delay" (seconds after the caption starts), "box_dur" (seconds the boxes show, from their start; without it
    until the caption ends), "voice_at" (seconds into the finished piece; replaces the start computed from the
    anchor), "ends_early": True (with "dur": the narrated caption ends where it ended in the silent video, and the rest
    of its piece plays on without a caption)."""
    return {"at": at, "text": text, **opts}


# Windows are camlog seconds; the comment above each piece names the camlog events it holds. A wait plays at WAIT (a
# job of a few seconds stays at 1.25 inside its piece); a long wait is cut to its start or its end (a hard cut inside
# the take), and so is a stretch of typing in a terminal. The pieces and captions are written from the recorded takes.
SPEC = {
    "clips": {
        # 1. 실행: the operator's terminal, deploy.py and invoke.py --all
        "10-run": [],
        # 2. 알아챔: the console's GenAI Observability
        "20-console": [],
        # 3. 추적: CloudWatch Omni, the slow question and its trace
        "30-omni-find": [],
        "40-omni-trace": [],
        # 4. 원인과 수정: Claude Code finds the cause, fixes the code and deploys again
        "50-claude": [],
        # 5. 확인: the question again, Omni's Compare, the alert
        "70-rerun": [],
        "71-omni-compare": [],
        "72-claude-alert": [],
    },
    # a card: kicker, title, rows (sentences; "accent" = the index of the accented row); "say" is its narration
    "cards": {
        "ko": {
            "card-intro": {"seconds": 4, "kicker": "Agent Telemetry", "title": "에이전트 텔레메트리",
                           "rows": ["AgentCore Runtime에 올립니다", "CloudWatch Omni로 찾습니다", "Claude Code로 고칩니다"],
                           "say": "며칠이 몇 분이 됐습니다. 그런데 어떤 질문은 아직 느리고 비쌉니다. 그 몇 분 안을 들여다봅니다."},
            "card-closing": {"seconds": 8, "kicker": "정리", "title": "여러분의 에이전트 하나로 PoC를 시작합니다",
                             "rows": ["Runtime에 올리면 실행 기록이 남습니다", "Omni에서 느린 질문을 끝까지 따라갑니다",
                                      "Claude Code가 원인을 찾고 고칩니다"]},
        },
    },
}

# The pictures of the architecture (demo_video/assets/<picture>-<lang>.png) and their texts per language: the intro's
# three steps (one picture and one narration sentence a step), and per chapter the same figure with that chapter's part
# dark, its kicker and title on top (the picture draws them from here).
FIGURES = {
    "fig-intro": {"steps": ["architecture-f1", "architecture-f2", "architecture-f3"],
                  "ko": {"say": ["질문이 두 에이전트를 지납니다.", "스팬이 CloudWatch에 쌓입니다.", "Claude Code가 묻고 고칩니다."]}},
    "fig-ch1": {"image": "chapter-1-f2", "seconds": 3,
                "ko": {"kicker": "1. 실행", "title": "에이전트를 올리기만 하면 실행 기록이 남습니다"}},
    "fig-ch2": {"image": "chapter-2-f2", "seconds": 3,
                "ko": {"kicker": "2. 알아챔", "title": "어느 에이전트가 토큰을 많이 쓰는지 봅니다"}},
    "fig-ch3": {"image": "chapter-3-f2", "seconds": 3,
                "ko": {"kicker": "3. 추적", "title": "느린 질문 하나를 끝까지 따라갑니다"}},
    "fig-ch4": {"image": "chapter-4-f2", "seconds": 3,
                "ko": {"kicker": "4. 원인과 수정", "title": "원인을 묻고 코드를 고칩니다"}},
    "fig-ch5": {"image": "chapter-5-f2", "seconds": 3,
                "ko": {"kicker": "5. 확인", "title": "전과 후를 숫자로 비교하고 경보를 겁니다"}},
}

# a reel names takes, cards and figures
REELS = {"main": ["card-intro", "fig-intro", "fig-ch1", "10-run", "fig-ch2", "20-console", "fig-ch3", "30-omni-find",
                  "40-omni-trace", "fig-ch4", "50-claude", "fig-ch5", "70-rerun", "71-omni-compare", "72-claude-alert",
                  "card-closing"]}
SPEC["reels"] = REELS

# how a narration speaks an on-screen name or a number, per language: the plugin's voice step replaces each name by its
# reading (the longest name first) before the text goes to the synthesizer, which then gets Hangul only
READINGS: dict[str, dict[str, str]] = {"ko": {
    "CloudWatch": "클라우드워치",
    "Claude Code": "클로드 코드",
}}


# ---------------------------------------------------------------------------------------------------- the rules

def chapter(take: str) -> int:
    """The chapter of a take, from the first digit of its name: 1x is 1. 실행, 2x 2. 알아챔, 3x and 4x 3. 추적, 5x
    4. 원인과 수정, 7x 5. 확인."""
    digit = int(take[0])
    if digit not in CHAPTER_OF:
        raise ValueError(f"the take {take!r} belongs to no chapter (its first digit is one of {sorted(CHAPTER_OF)})")
    return CHAPTER_OF[digit]


def piece_names(take: str, pieces: list[dict]) -> list[str]:
    """The pieces' file names, <take>.<n> from 1."""
    return [f"{take}.{n}" for n in range(1, len(pieces) + 1)]


def _pieces(spec: dict) -> list[tuple[str, dict]]:
    """(<take>.<n>, piece) for every piece of a spec, take by take."""
    return [(name, part) for take, pieces in spec["clips"].items()
            for name, part in zip(piece_names(take, pieces), pieces)]


def text_problems(text: str, sentence: bool) -> list[str]:
    """What is wrong with one text: every text keeps the length, character and wording rules; a sentence is also one
    sentence in the 합니다 style."""
    found = []
    if len(text) > LIMIT:
        found.append(f"{len(text)} characters, more than {LIMIT}")
    found += [f"holds {what}" for ch, what in BANNED.items() if ch in text]
    if SPEED.search(text):
        found.append("names a speed")
    if RECORDING.search(text):
        found.append("talks about the recording")
    if sentence:
        body = text.rstrip(".")
        if not body.endswith("니다"):
            found.append("is not one sentence in the 합니다 style (it must end in 니다)")
        elif re.search(r"[.?!](\s|$)", body):
            found.append("is more than one sentence")
    return found


def text_line(name: str, text: str, sentence: bool) -> list[str]:
    """One line for a text that breaks the rules, naming every rule it breaks; none for a text that keeps them."""
    broken = text_problems(text, sentence)
    return [f"{name}: {text!r} {'; '.join(broken)}"] if broken else []


def card_texts(card: dict) -> list[str]:
    """A card's texts in the order they show: kicker, title, then the rows."""
    return [card["kicker"], card["title"], *card.get("rows", [])]


def key_problems(item: dict, known: tuple[str, ...], kind: str) -> list[str]:
    """Each key of a caption, a card or a figure's texts that neither build reads, one line each: a misspelled
    "ends_early" or "box_dur", or a "box" on a card, would otherwise be dropped without a word."""
    return [f"the key {k!r} is not one the build knows ({kind}'s keys: {', '.join(known)})"
            for k in item if k not in known]


def problems(spec: dict, lang: str, figures: dict | None = None) -> list[str]:
    """Every text of the spec and of the figures (FIGURES unless given) against the rules, one line each."""
    figures = FIGURES if figures is None else figures
    found = []
    if lang not in spec["cards"]:
        return [f"no texts in the language {lang!r} (there are: {', '.join(sorted(spec['cards']))})"]
    cards = spec["cards"][lang]
    for name, card in cards.items():
        found += [f"{name}: {p}" for p in key_problems(card, CARD_KEYS, "a card")]
        checks = [(card["kicker"], False), (card["title"], False), *((r, True) for r in card.get("rows", []))]
        for text, sentence in checks:
            found += text_line(name, text, sentence)
    for name, figure in figures.items():
        if lang not in figure:
            found.append(f"{name}: no texts in the language {lang!r}")
            continue
        texts = figure[lang]
        found += [f"{name}: {p}" for p in key_problems(texts, FIGURE_KEYS, "a figure's texts")]
        checks = [(texts[k], k == "title") for k in ("kicker", "title") if k in texts]
        for text, sentence in checks:
            found += text_line(name, text, sentence)
    per_chapter = dict.fromkeys(BUDGET, 0)
    for take, pieces in spec["clips"].items():
        try:
            n = chapter(take)
        except ValueError as e:
            found.append(str(e))
            continue
        for name, part in zip(piece_names(take, pieces), pieces):
            beats = part["beats"].get(lang, [])
            per_chapter[n] += len(beats)
            for b in beats:
                found += [f"{name}: {b['text']!r}: {p}" for p in key_problems(b, CAPTION_KEYS, "a caption")]
                if not isinstance(b["at"], str):
                    found.append(f"{name}: {b['text']!r} is anchored to raw seconds ({b['at']}), not to a shot or a note")
                found += text_line(name, b["text"], True)
    for c, n in per_chapter.items():
        if n > BUDGET[c]:
            found.append(f"{CHAPTERS[c]}: {n} captions, more than its budget of {BUDGET[c]}")
    known = set(spec["clips"]) | set(cards) | set(figures)
    for reel, segments in spec["reels"].items():
        found += [f"reel {reel}: {s!r} is neither a take, a card nor a figure of this file"
                  for s in segments if s not in known]
    return found


def numbers(text: str) -> set[int]:
    """The integer parts of the numbers a text writes ("47.2" is 47, "1,234" is 1234)."""
    return {int(float(m.replace(",", ""))) for m in NUMBER.findall(text)}


def number_problems(spec: dict, lang: str, texts: dict[str, str]) -> list[str]:
    """A caption says only numbers its take showed: every number of a caption, by its integer part, is among the
    numbers of the text its take's frames showed (texts: the raw take's name -> that text, out/raw/<take>.texts.txt).
    One line per caption, naming the numbers the take did not show."""
    found = []
    for take, pieces in spec["clips"].items():
        for name, part in zip(piece_names(take, pieces), pieces):
            shown = numbers(texts.get(part["raw"], ""))
            for b in part["beats"].get(lang, []):
                missing = sorted(numbers(b["text"]) - shown)
                if missing:
                    found.append(f"{name}: {b['text']!r} says {', '.join(map(str, missing))}, which the take "
                                 f"{part['raw']} did not show")
    return found


def used_names(spec: dict) -> set[str]:
    """The takes, cards and figures that at least one reel names."""
    return {s for segments in spec["reels"].values() for s in segments}


def picture(stem: str, lang: str) -> Path:
    """A figure's picture: demo_video/assets/<stem>-<lang>.png."""
    return ASSETS / f"{stem}-{lang}.png"


def figure_pictures(name: str, lang: str, figures: dict | None = None) -> list[Path]:
    """The pictures a figure shows: the intro's steps in order, or a chapter's one picture."""
    figure = (FIGURES if figures is None else figures)[name]
    return [picture(s, lang) for s in figure["steps"]] if "steps" in figure else [picture(figure["image"], lang)]


def figure_lines(name: str, lang: str, figures: dict | None = None) -> list[tuple[str, str]]:
    """(voice name, narration) of a figure in one language: the intro's steps <name>.<n> from 1, one each; a chapter's
    picture <name>; none when its texts carry no "say"."""
    figure = (FIGURES if figures is None else figures)[name]
    say = figure.get(lang, {}).get("say")
    if say is None:
        return []
    if "steps" in figure:
        return [(f"{name}.{n}", s) for n, s in enumerate(say, 1)]
    return [(name, say)]


def figure_segments(name: str, lang: str, voiced: bool, figures: dict | None = None) -> list[dict]:
    """A figure as the plugin's reel takes it: the intro's steps one "steps" segment (STEP_SECONDS a picture, each
    dissolving in over STEP_DISSOLVE), a chapter's picture one "image" segment of its seconds. In the voiced build they
    carry their voices (voice/<lang>/<voice name>.mp3), the steps' first VOICE_DELAY seconds into the first picture."""
    figure = (FIGURES if figures is None else figures)[name]
    files = [str(p) for p in figure_pictures(name, lang, figures)]
    voices = [f"voice/{lang}/{n}.mp3" for n, _ in figure_lines(name, lang, figures)] if voiced else []
    if "steps" in figure:
        segment = {"steps": files, "seconds": STEP_SECONDS, "dissolve": STEP_DISSOLVE}
        return [segment | ({"voices": voices, "voice_at": VOICE_DELAY} if voices else {})]
    return [{"image": files[0], "seconds": figure["seconds"]} | ({"voice": voices[0]} if voices else {})]


def spoken(text: str, readings: dict[str, str]) -> str:
    """A narration as the synthesizer gets it: the plugin's rule for readings (edit_demo.py voice --readings), plain
    substrings, the longest first, each place replaced once."""
    keys = sorted((k for k in readings if k), key=len, reverse=True)
    return re.sub("|".join(map(re.escape, keys)), lambda m: readings[m.group(0)], text) if keys else text


def box_count(box) -> int:
    """How many rectangles a beat's "box" draws: [x, y, w, h], a list of them, or one 'shot:<key>' / 'mark:<key>'."""
    if not isinstance(box, (list, tuple)):
        return 0 if box is None else 1
    return 0 if not box else len(box) if isinstance(box[0], (list, tuple)) else 1


def say_problems(say, lang: str) -> list[str]:
    """What is wrong with one narration: it is sentences in the 합니다 style (each ends in 니다., the last may leave out
    its full stop), holds none of the three characters a caption may not hold, and is Hangul only once READINGS is
    applied. A narration has no length limit."""
    if not isinstance(say, str) or not say.strip():
        return ["the narration is empty"]
    found = []
    sentences = re.split(r"(?<=[.?!])\s+", say.strip())
    for i, s in enumerate(sentences):
        if not (s.endswith("니다.") or (i == len(sentences) - 1 and s.endswith("니다"))):
            found.append(f"the narration {say!r}: the sentence {s!r} does not end in 니다. (the 합니다 style)")
    found += [f"the narration {say!r} holds {what}" for ch, what in BANNED.items() if ch in say]
    heard = spoken(say, READINGS.get(lang, {}))
    left = re.findall(r"[A-Za-z]+|[0-9]+", heard)                  # what the plugin's --hangul-only refuses
    if left:
        found.append(f"the narration {say!r} still holds {', '.join(map(repr, left))} after the readings (spoken: "
                     f"{heard!r}): give it a reading in READINGS[{lang!r}] or write it in Hangul")
    return found


def is_number(value) -> bool:
    """A finite number as a beat may give it, of seconds or of pixels (not a text, not true or false)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def frame_problems(box) -> list[str]:
    """A box given as numbers, [x, y, w, h] or a list of them, is four numbers with a size that lie inside FRAME, each
    rounded to a pixel first (the rule of the plugin's clip step, which finds it only once the script files are written
    and the clips before it are cut). A box from the camlog ('shot:<key>', 'mark:<key>') is left to the clip step."""
    if not isinstance(box, (list, tuple)) or not box:
        return []
    found = []
    for rect in box if isinstance(box[0], (list, tuple)) else [box]:
        if not (isinstance(rect, (list, tuple)) and len(rect) == 4 and all(is_number(v) for v in rect)):
            found.append(f"the box {rect!r} needs four numbers [x, y, w, h]")
            continue
        x, y, w, h = (round(v) for v in rect)
        if w <= 0 or h <= 0 or x < 0 or y < 0 or x + w > FRAME[0] or y + h > FRAME[1]:
            found.append(f"the box {list(rect)} has no size or lies outside the {FRAME[0]}x{FRAME[1]} frame")
    return found


def value_problems(b: dict) -> list[str]:
    """A caption's own values for the voiced build: "voice_at" a number; "ends_early" true or false, and true only on
    a narrated caption with "dur"; "box_delay" a number of 0 or more and "box_dur" a number above 0, each only beside
    a box; a box given as numbers inside the frame (frame_problems). Where the voice starts in its piece is checked
    once the pieces are split, see voiced_problems; where an early end falls, see early_end_problems."""
    found = []
    if "voice_at" in b and not is_number(b["voice_at"]):
        found.append(f'"voice_at" must be a number of seconds (it is {b["voice_at"]!r})')
    if "ends_early" in b and not isinstance(b["ends_early"], bool):
        found.append(f'"ends_early" must be true or false (it is {b["ends_early"]!r})')
    elif b.get("ends_early") and "dur" not in b:
        found.append('"ends_early" on a caption without "dur" (it ends the caption where its "dur" ended it)')
    elif b.get("ends_early") and "say" not in b:
        found.append('"ends_early" on a caption without a narration (only a narrated caption is held)')
    for field in ("box_delay", "box_dur", "what"):
        if field in b and not box_count(b.get("box")):
            found.append(f'"{field}" on a caption without a box')
    if box_count(b.get("box")):
        found += frame_problems(b["box"])
        if "box_delay" in b and not (is_number(b["box_delay"]) and b["box_delay"] >= 0):
            found.append(f'"box_delay" must be a number of seconds, 0 or more (it is {b["box_delay"]!r})')
        if "box_dur" in b and not (is_number(b["box_dur"]) and b["box_dur"] > 0):
            found.append(f'"box_dur" must be a number of seconds above 0 (it is {b["box_dur"]!r})')
    return found


def what_problems(b: dict) -> list[str]:
    """A caption's boxes each have a short phrase in "what" that says what the box points at (the review page shows it
    beside the box)."""
    n, what = box_count(b.get("box")), b.get("what")
    if n and not what:
        return ['a box without "what" (one short phrase per box saying what it points at)']
    if what is None or not n:
        return []                                                  # a "what" with no box: see value_problems
    if not isinstance(what, list) or not all(isinstance(w, str) and w.strip() for w in what):
        return ['"what" must be a list of short phrases, one per box']
    return [f'{n} box(es) but {len(what)} phrase(s) in "what" (one per box)'] if len(what) != n else []


def narration_problems(spec: dict, lang: str) -> list[str]:
    """Every narration and box of the spec and of the figures against the rules of the voiced build, one line each,
    naming the card, the figure or the caption (its piece as the silent build names it, and its text). The intro's
    steps carry one narration a step."""
    found, used = [], used_names(spec)
    for name, card in spec["cards"].get(lang, {}).items():
        if "say" in card:
            found += [f"{name}: {p}" for p in say_problems(card["say"], lang)]
            if name not in used:
                found.append(f"{name}: a narration on a card that no reel uses")
    for name, figure in FIGURES.items():
        say = figure.get(lang, {}).get("say")
        if say is None:
            continue
        if "steps" in figure and not (isinstance(say, list) and len(say) == len(figure["steps"])):
            found.append(f"{name}: \"say\" must be a list of {len(figure['steps'])} narrations, one a step")
            continue
        for _, line in figure_lines(name, lang):
            found += [f"{name}: {p}" for p in say_problems(line, lang)]
        if name not in used:
            found.append(f"{name}: a narration on a figure that no reel uses")
    for take, pieces in spec["clips"].items():
        for name, part in zip(piece_names(take, pieces), pieces):
            for b in part["beats"].get(lang, []):
                who = f"{name}: {b['text']!r}"
                found += [f"{who}: {p}" for p in value_problems(b) + what_problems(b)]
                if "say" in b:
                    found += [f"{who}: {p}" for p in say_problems(b["say"], lang)]
                    if take not in used:
                        found.append(f"{who}: a narration on a piece that no reel uses")
    return found


def anchor_seconds(at: str, log: list[dict]) -> float | None:
    """The camlog second of an anchor as edit_demo.py reads it ('shot:<key>[#n]', 'note:<kind>[#n]', '<kind>[#n]'), or
    None when the camlog holds no such event."""
    spec, _, nth = at.partition("#")
    n = int(nth) if nth else 1
    kind, _, arg = spec.partition(":")
    if kind == "note":
        kind, arg = arg, ""
    hits = [e for e in log if e["kind"] == kind and (kind != "shot" or e.get("key") == arg)]
    return float(hits[n - 1]["t"]) if len(hits) >= n else None


def take_seconds(path: Path) -> float:
    """The length of a raw take as ffprobe reads it (the camlog runs on a little after the video ends)."""
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         check=True, capture_output=True, text=True).stdout
    return float(out)


def window_problems(spec: dict, lang: str, raw: Path, takes: set[str]) -> list[str]:
    """Each piece of the given takes against its take, and each caption against the take's camlog: the window starts
    before it ends and ends inside the take; the anchor is there, it falls inside its piece with at least ROOM seconds
    of the finished piece after it, and an explicit "dur" ends before the next caption starts."""
    found, logs, lengths = [], {}, {}
    for take in sorted(takes):
        pieces = spec["clips"][take]
        for name, part in zip(piece_names(take, pieces), pieces):
            if not part["start"] < part["end"]:
                found.append(f"{name}: its window {part['start']}..{part['end']} does not start before it ends")
                continue
            if part["raw"] not in lengths:
                lengths[part["raw"]] = take_seconds(raw / f"{part['raw']}.webm")
            if part["end"] > lengths[part["raw"]] + 0.01:
                found.append(f"{name}: its window ends at {part['end']} s, beyond the take {part['raw']} "
                             f"({lengths[part['raw']]:.2f} s)")
            starts = []                                   # each caption's start in the finished piece, and its beat
            for b in part["beats"].get(lang, []):
                if part["raw"] not in logs:
                    logs[part["raw"]] = json.loads((raw / f"{part['raw']}.camlog.json").read_text())["log"]
                t = anchor_seconds(b["at"], logs[part["raw"]])
                if t is None:
                    found.append(f"{name}: {b['text']!r} is anchored to {b['at']!r}, which the camlog of {part['raw']} "
                                 "does not hold")
                    continue
                t += float(b.get("offset", 0))
                if not part["start"] <= t or (part["end"] - t) / part["speed"] < ROOM:
                    found.append(f"{name}: {b['text']!r} falls at {t:.2f} s, outside its piece {part['start']}.."
                                 f"{part['end']} or less than {ROOM} s of the piece before its end")
                    continue
                starts.append(((t - part["start"]) / part["speed"], b))
            starts.sort(key=lambda x: x[0])
            for (t0, b), (t1, _) in zip(starts, starts[1:]):
                if "dur" in b and t0 + float(b["dur"]) > t1:
                    found.append(f"{name}: {b['text']!r} runs into the next caption (it ends at {t0 + float(b['dur']):.2f}"
                                 f" s of the piece, the next starts at {t1:.2f} s)")
    return found


# ---------------------------------------------------------------------------------------- the plugin's script files

def clip_script(part: dict, lang: str) -> dict:
    """edit_demo.py's script for a piece: no title (the chapter figures carry it), the window, the speed, the beats
    (with the fields of a silent caption only: a narration and its boxes stay out of the silent build)."""
    return {"start": part["start"], "end": part["end"], "speed": part["speed"],
            "beats": [{k: v for k, v in b.items() if k in SILENT_FIELDS} for b in part["beats"].get(lang, [])]}


def card_lines(card: dict) -> list[list]:
    lines = [["kicker", card["kicker"]], ["title", card["title"]]]
    rows = card.get("rows", [])
    if rows:
        lines.append(["gap"])
    for i, row in enumerate(rows):
        lines.append(["row", row, "accent"] if card.get("accent") == i else ["row", row])
    return lines


def reel_manifest(spec: dict, reel: str, lang: str) -> dict:
    """edit_demo.py's reel: cards, figures (figure_segments) and the pieces of each take in order; the pieces of one
    take meet in hard cuts."""
    segments = []
    for name in spec["reels"][reel]:
        if name in FIGURES:
            segments += figure_segments(name, lang, voiced=False)
            continue
        if name not in spec["clips"]:
            segments.append({"file": f"cards/{lang}/{name}.mp4"})
            continue
        names = piece_names(name, spec["clips"][name])
        for i, file in enumerate(names):
            entry = {"file": f"clips/{lang}/{file}.mp4"}
            if i > 0:
                entry["fade_in"] = 0
            if i < len(names) - 1:
                entry["fade_out"] = 0
            segments.append(entry)
    return {"fade": 0.4, "segments": segments}


def reel_seconds(spec: dict, reel: str, lang: str) -> float:
    """A reel's length as the plugin cuts it without voices: each card and figure its seconds (the intro's steps
    STEP_SECONDS a picture), each piece (end - start) / speed."""
    cards = spec["cards"][lang]

    def seconds(n: str) -> float:
        if n in FIGURES:
            return sum(s["seconds"] * len(s.get("steps", [None])) for s in figure_segments(n, lang, voiced=False))
        if n in cards:
            return cards[n]["seconds"]
        return sum((p["end"] - p["start"]) / p["speed"] for p in spec["clips"][n])
    return sum(seconds(n) for n in spec["reels"][reel])


def write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def reel_file(reel: str, lang: str) -> str:
    return f"agent-telemetry-{reel}-{lang}"


def clip_command(plugin: Path, name: str, part: dict, lang: str, out: Path, folder: str | None = None) -> list[str]:
    """edit_demo.py clip for one piece, its script and clip in scripts/<folder>/ and clips/<folder>/ (the language's
    folder unless given). A piece with no beats is cut without captions: the plugin would otherwise burn the camera's
    shot labels, which are notes for the person who records."""
    folder = folder or lang
    cmd = [sys.executable, str(plugin / "edit_demo.py"), "clip", str(out / "raw" / f"{part['raw']}.webm"),
           "--script", str(out / "scripts" / folder / f"{name}.json"),
           "--out", str(out / "clips" / folder / f"{name}.mp4")]
    return cmd + ([] if part["beats"].get(lang) else ["--no-captions"])


# ------------------------------------------------------------------------------- the voiced build's script files

def voiced_script(part: dict, lang: str) -> dict:
    """edit_demo.py's script for a piece of the voiced build: as the silent one, plus each caption's boxes and their
    delay; a narrated caption is held to the clip's last frame, so that a frame the reel holds for its voice still
    shows the caption and its boxes (the piece holds one caption, see split_piece)."""
    beats = [{k: v for k, v in b.items() if k in VOICED_FIELDS} | ({"hold": True} if "say" in b else {})
             for b in part["beats"].get(lang, [])]
    return {"start": part["start"], "end": part["end"], "speed": part["speed"], "beats": beats}


def split_piece(part: dict, lang: str, log: list[dict]) -> list[dict]:
    """A piece as the voiced build cuts it, one caption per piece: a piece with several captions is cut before each
    later caption, SPLIT_LEAD seconds of the take before its anchor (with its offset); the first keeps the piece's
    start, the last its end, all its take and speed. `log` is the camlog of the piece's raw take."""
    beats = part["beats"].get(lang, [])
    if len(beats) < 2:
        return [copy.deepcopy(part)]
    timed = []
    for b in beats:
        t = anchor_seconds(b["at"], log)
        if t is None:
            raise SystemExit(f"{b['text']!r} is anchored to {b['at']!r}, which the camlog of {part['raw']} "
                             "does not hold")
        timed.append((t + float(b.get("offset", 0)), b))
    timed.sort(key=lambda x: x[0])
    cuts = [part["start"], *(round(t - SPLIT_LEAD, 3) for t, _ in timed[1:]), part["end"]]
    return [{**copy.deepcopy(part), "start": cuts[i], "end": cuts[i + 1], "beats": {lang: [copy.deepcopy(b)]}}
            for i, (_, b) in enumerate(timed)]


def early_end(b: dict, part: dict, log: list[dict]) -> float:
    """The take's second at which a caption ended in the silent video: its start plus its "dur" (at least
    CAPTION_LEAST) in the finished piece, turned back into seconds of the take."""
    return round(part["start"] + (caption_start(b, part, log) + max(float(b["dur"]), CAPTION_LEAST)) * part["speed"], 3)


def split_at_early_end(part: dict, lang: str, log: list[dict]) -> list[dict]:
    """A piece of one caption as the voiced build cuts it: when its caption has "ends_early" (and "dur"), the piece
    ends where the caption ended in the silent video, and the rest of its window becomes a piece without a caption
    (the same take and speed; the voice runs on over it). Any other piece comes back as it is."""
    said = [b for b in part["beats"].get(lang, []) if b.get("ends_early") is True and "dur" in b]
    if len(part["beats"].get(lang, [])) != 1 or not said:
        return [part]
    cut = early_end(said[0], part, log)
    if not part["start"] < cut < part["end"]:
        return [part]                                              # early_end_problems names it
    return [{**part, "end": cut}, {**copy.deepcopy(part), "start": cut, "beats": {lang: []}}]


def voiced(spec: dict, lang: str, logs: dict[str, list]) -> dict:
    """The spec as the voiced build cuts it: every piece with several captions split (split_piece), and every caption
    that ends early given a piece of its own up to its end (split_at_early_end), so that the pieces of a take are
    numbered anew; the cards and reels as they are. `logs`: the camlog of each raw take, by its name."""
    out = copy.deepcopy(spec)
    out["clips"] = {take: [p for part in pieces for p in _voiced_of(part, lang, logs)]
                    for take, pieces in spec["clips"].items()}
    return out


def _voiced_of(part: dict, lang: str, logs: dict[str, list]) -> list[dict]:
    """The voiced pieces that one piece of the spec becomes."""
    log = logs.get(part["raw"], [])
    return [q for p in split_piece(part, lang, log) for q in split_at_early_end(p, lang, log)]


def early_end_problems(spec: dict, lang: str, logs: dict[str, list]) -> list[str]:
    """A caption that ends early leaves ROOM seconds of its finished piece to itself and to the piece after it, and
    its box shows whole before the caption ends (a box shows from the caption's start plus its delay, the plugin's
    rule, for "box_dur" seconds or to the caption's end). One line each, naming the caption by its piece of the spec."""
    found = []
    for take, pieces in spec["clips"].items():
        for name, part in zip(piece_names(take, pieces), pieces):
            log = logs.get(part["raw"], [])
            for p in split_piece(part, lang, log):
                for b in p["beats"].get(lang, []):
                    if b.get("ends_early") is not True or "dur" not in b:
                        continue
                    who, cut = f'{name}: {b["text"]!r}: "ends_early"', early_end(b, p, log)
                    shows, rest = max(float(b["dur"]), CAPTION_LEAST), (p["end"] - cut) / p["speed"]
                    if shows < ROOM:
                        found.append(f"{who} shows the caption {shows:.2f} s, less than {ROOM} s (ROOM)")
                    if rest < ROOM:
                        found.append(f"{who} ends the caption at {cut} s of the take and leaves {rest:.2f} s of its "
                                     f"piece after the caption, less than {ROOM} s (ROOM)")
                    if not box_count(b.get("box")) or rest < ROOM:
                        continue
                    end = (cut - p["start"]) / p["speed"]          # the caption's end in its finished piece
                    begins = caption_start(b, p, log) + _box_delay(b, p["speed"])
                    if round(begins - end, 6) >= 0:
                        found.append(f"{who} ends the caption at {end:.2f} s of its piece, before its box would show "
                                     f"(from {begins:.2f} s)")
                    elif "box_dur" in b and round(begins + float(b["box_dur"]) - end, 6) > 0:
                        found.append(f'{who} ends the caption at {end:.2f} s of its piece, before its box ends at '
                                     f'{begins + float(b["box_dur"]):.2f} s: shorten "box_dur" to {end - begins:.2f} s '
                                     "or less")
    return found


def _box_delay(b: dict, speed: float) -> float:
    """Seconds after its caption starts that a box shows: "box_delay", or, the plugin's rule, the camera's arrival on a
    shot the caption is anchored to (CAMERA_MOVE / speed + 0.2), else 0."""
    if "box_delay" in b:
        return float(b["box_delay"])
    return CAMERA_MOVE / speed + 0.2 if str(b["at"]).startswith("shot:") else 0.0


def _narrated(spec: dict, lang: str):
    """(name, card, figure or caption, piece or None) for every narration of a voiced spec: cards by their name,
    figures by their voice names (figure_lines; the item a figure's title, or its name, and the one narration), pieces
    by <take>.<n>."""
    for name, card in spec["cards"][lang].items():
        if "say" in card:
            yield name, card, None
    for figure in FIGURES:
        title = FIGURES[figure].get(lang, {}).get("title", figure)
        for name, say in figure_lines(figure, lang):
            yield name, {"title": title, "say": say}, None
    for name, part in _pieces(spec):
        said = [b for b in part["beats"].get(lang, []) if "say" in b]
        if len(said) > 1:
            raise ValueError(f"{name} holds {len(said)} narrations: split its captions first (voiced)")
        if said:
            yield name, said[0], part


def voice_lines(spec: dict, lang: str) -> dict[str, str]:
    """The plugin's lines.json for a voiced spec: each narration's name and its text as written (the voice step applies
    READINGS)."""
    return {name: item["say"] for name, item, _ in _narrated(spec, lang)}


def voice_starts(spec: dict, lang: str, logs: dict[str, list]) -> dict[str, float]:
    """Seconds into its segment that each narration of a voiced spec starts: a card's VOICE_DELAY; a caption's start in
    the finished piece, max(0, (anchor + offset - start) / speed), plus VOICE_DELAY, unless the beat gives "voice_at"."""
    def start(item: dict, part: dict | None) -> float:
        if part is None:
            return VOICE_DELAY
        if "voice_at" in item:
            return float(item["voice_at"])
        return round(caption_start(item, part, logs[part["raw"]]) + VOICE_DELAY, 3)
    return {name: start(item, part) for name, item, part in _narrated(spec, lang)}


def caption_start(b: dict, part: dict, log: list[dict]) -> float:
    """Seconds into its finished piece that a caption starts: max(0, (anchor + offset - start) / speed)."""
    return max(0.0, (anchor_seconds(b["at"], log) + float(b.get("offset", 0)) - part["start"]) / part["speed"])


def voiced_problems(spec: dict, lang: str, logs: dict[str, list]) -> list[str]:
    """A "voice_at" given on a caption of a voiced spec lies inside its piece and not before its caption starts (a
    voice never speaks of what is not on the screen yet), one line each, naming the voiced piece and the caption."""
    found = []
    for name, part in _pieces(spec):
        for b in part["beats"].get(lang, []):
            if "voice_at" not in b or not is_number(b["voice_at"]):
                continue                                           # a value that is no number: value_problems
            at, begins = b["voice_at"], round(caption_start(b, part, logs[part["raw"]]), 3)
            length = (part["end"] - part["start"]) / part["speed"]
            who = f'{name}: {b["text"]!r}: "voice_at" {at} s'
            if at < begins:
                found.append(f"{who} lies before its caption's start at {begins:.2f} s")
            elif at > length:
                found.append(f"{who} lies beyond its piece ({length:.2f} s long)")
    return found


def reel_texts(spec: dict, reel: str, lang: str) -> dict:
    """The review page's texts for the narrations of one reel of a voiced spec: the caption (a card's or a figure's
    title), the narration as written, and what each box points at."""
    def segment_names(s: str) -> list[str]:
        if s in FIGURES:
            return [n for n, _ in figure_lines(s, lang)]
        return piece_names(s, spec["clips"][s]) if s in spec["clips"] else [s]
    names = {n for s in spec["reels"][reel] for n in segment_names(s)}
    return {name: {"caption": item["title"] if part is None else item["text"], "say": item["say"],
                   "what": list(item.get("what") or [])} for name, item, part in _narrated(spec, lang) if name in names}


def voiced_manifest(spec: dict, reel: str, lang: str, at: dict[str, float]) -> dict:
    """edit_demo.py's reel for a voiced spec, with the build's thresholds: a card is its picture for its seconds, a
    figure its segment with its voices (figure_segments); the pieces of a take meet in hard cuts and share a group, so
    that a voice may run on over its take's later pieces without a caption, never into another take, a card or a
    figure; a piece with a caption and no narration has a group of its own, so that no voice runs on over it. A card or
    piece whose name is in `at` carries its voice, starting that many seconds into the segment."""
    def narrated(entry: dict, name: str) -> dict:
        return entry | ({"voice": f"voice/{lang}/{name}.mp3", "voice_at": at[name]} if name in at else {})
    segments = []
    for name in spec["reels"][reel]:
        if name in FIGURES:
            segments += figure_segments(name, lang, voiced=True)
            continue
        if name not in spec["clips"]:
            segments.append(narrated({"image": f"cards/{lang}/{name}.png",
                                      "seconds": spec["cards"][lang][name]["seconds"]}, name))
            continue
        names = piece_names(name, spec["clips"][name])
        for i, (file, part) in enumerate(zip(names, spec["clips"][name])):
            beats = part["beats"].get(lang, [])
            unsaid = beats and not any("say" in b for b in beats)
            entry = {"file": f"clips/{lang}-voice/{file}.mp4", "group": file if unsaid else name}
            if i > 0:
                entry["fade_in"] = 0
            if i < len(names) - 1:
                entry["fade_out"] = 0
            segments.append(narrated(entry, file))
    return {"fade": 0.4, "voice_gap": VOICE_GAP, "voice_tail": VOICE_TAIL, "loudness": LOUDNESS, "segments": segments}


# ---------------------------------------------------------------------------------------------------------- run

def run(spec: dict, lang: str = "ko", out: Path = OUT, check_only: bool = False) -> None:
    found = problems(spec, lang)
    if found:
        _stop(found, "text(s) break the rules; nothing was written")
    for take, pieces in spec["clips"].items():
        for name, part in zip(piece_names(take, pieces), pieces):
            write(out / "scripts" / lang / f"{name}.json", clip_script(part, lang))
    write(out / "cards" / lang / "cards.json", {n: {"seconds": card["seconds"], "lines": card_lines(card)}
                                                for n, card in spec["cards"][lang].items()})
    for reel in spec["reels"]:
        write(out / "reels" / f"{reel_file(reel, lang)}.json", reel_manifest(spec, reel, lang))
    parts = [p for pieces in spec["clips"].values() for p in pieces]
    beats = sum(len(p["beats"].get(lang, [])) for p in parts)
    print(f"checked: {len(spec['cards'][lang])} cards, {len(FIGURES)} figures, {len(spec['clips'])} takes in "
          f"{len(parts)} pieces with {beats} captions, {len(spec['reels'])} reels; script files in {out}")
    print("reels: " + ", ".join(f"{reel} {int(s // 60)}:{round(s % 60):02d}" for reel in spec["reels"]
                                for s in [reel_seconds(spec, reel, lang)]))
    if check_only:
        return
    plugin = _plugin()
    _need_pictures(spec, lang)
    used = used_names(spec) & set(spec["clips"])
    _need_raws(spec, used, out)
    found = window_problems(spec, lang, out / "raw", used) + number_problems(spec, lang, _screen_texts(spec, used, out))
    if found:
        _stop(found, "caption(s) do not sit in their pieces or say what their takes did not show; nothing was cut")
    for take in sorted(used):
        for name, part in zip(piece_names(take, spec["clips"][take]), spec["clips"][take]):
            subprocess.run(clip_command(plugin, name, part, lang, out), check=True)
    subprocess.run([sys.executable, str(plugin / "make_cards.py"), str(out / "cards" / lang / "cards.json"),
                    "--out", str(out / "cards" / lang)], check=True)
    for reel in spec["reels"]:
        subprocess.run([sys.executable, str(plugin / "edit_demo.py"), "reel", str(out / "reels" / f"{reel_file(reel, lang)}.json"),
                        "--out", str(out / "reels" / f"{reel_file(reel, lang)}.mp4")], check=True, cwd=out)


def run_voice(spec: dict, lang: str = "ko", out: Path = OUT, check_only: bool = False) -> None:
    """The narrated reels beside the silent ones. Every check comes before anything is written: the texts, the
    narrations and boxes, the raw takes, each caption in its piece and, once split, in its own piece, and where each
    given voice start lies in its piece. Then the script files, the lines, the readings and the review page's texts;
    without check_only the clips, any missing card and the voices; the manifests; without check_only, per reel: the
    reel, its audit (a failed one stops the build), the boxes of its pieces, its review page."""
    found = problems(spec, lang)
    if found:
        _stop(found, "text(s) break the rules; nothing was written")
    if lang not in VOICES:
        _stop([f"no voice for the language {lang!r} (there are: {', '.join(sorted(VOICES))})"],
              "language without a voice; nothing was written")
    found = narration_problems(spec, lang)
    if found:
        _stop(found, "narration(s) or box(es) break the rules; nothing was written")
    plugin = None if check_only else _plugin(("edit_demo.py", "make_cards.py", "check_demo.py"))
    if plugin:
        _need_pictures(spec, lang)
    used = used_names(spec) & set(spec["clips"])
    _need_raws(spec, used, out)
    found = window_problems(spec, lang, out / "raw", used)
    if plugin:
        found += number_problems(spec, lang, _screen_texts(spec, used, out))
    if found:
        _stop(found, "caption(s) do not sit in their pieces or say what their takes did not show; nothing was written")
    logs = {r: json.loads((out / "raw" / f"{r}.camlog.json").read_text())["log"]
            for r in sorted({p["raw"] for t in used for p in spec["clips"][t]})}
    in_reels = {**spec, "clips": {t: pieces for t, pieces in spec["clips"].items() if t in used}}  # the spec's order
    found = early_end_problems(in_reels, lang, logs)
    if found:
        _stop(found, "caption(s) cannot end early as asked; nothing was written")
    v = voiced(in_reels, lang, logs)
    found = window_problems(v, lang, out / "raw", used)
    if found:
        _stop(found, "caption(s) do not sit in their own pieces once split (one caption per piece); nothing was written")
    found = voiced_problems(v, lang, logs)
    if found:
        _stop(found, "voice start(s) do not fit their pieces once split; nothing was written")

    scripts, voice = out / "scripts" / f"{lang}-voice", out / "voice" / lang
    for name, part in _pieces(v):
        write(scripts / f"{name}.json", voiced_script(part, lang))
    lines = voice_lines(v, lang)
    write(voice / "lines.json", lines)
    write(voice / "readings.json", READINGS.get(lang, {}))
    for reel in v["reels"]:
        write(_report(out, reel, lang) / "texts.json", reel_texts(v, reel, lang))
    if plugin:
        _clips_cards_and_voices(plugin, v, lang, out)
    at = voice_starts(v, lang, logs)
    for reel in v["reels"]:
        write(out / "reels" / f"{reel_file(reel, lang)}-voice.json", voiced_manifest(v, reel, lang, at))
    on_cards = sum(1 for n in lines if n in v["cards"][lang])
    on_figures = sum(len(figure_lines(f, lang)) for f in FIGURES)
    print(f"checked (voice): {len(v['clips'])} takes in {len(_pieces(v))} pieces, one caption at most each "
          f"({sum(len(spec['clips'][t]) for t in v['clips'])} before the split), {len(lines)} narrations ({on_cards} on "
          f"cards, {on_figures} on figures, {len(lines) - on_cards - on_figures} on captions), {len(v['reels'])} reels; "
          f"files in {out}")
    for take in v["clips"]:
        for line in _renamed(spec["clips"][take], take, lang, logs):
            print(f"  {line}")
    if plugin:
        for reel in v["reels"]:
            _reel_and_checks(plugin, v, reel, lang, out)


def _clips_cards_and_voices(plugin: Path, v: dict, lang: str, out: Path) -> None:
    """The clips of a voiced spec, the card pictures the silent build has not made yet, then the plugin's voice step
    (only what changed is synthesized). The clips come first: a box the clip step refuses stops the build before
    anything is synthesized."""
    voice, py = out / "voice" / lang, sys.executable
    for name, part in _pieces(v):
        _step(clip_command(plugin, name, part, lang, out, folder=f"{lang}-voice"), f"the piece {name}")
    cards, used = v["cards"][lang], used_names(v)
    missing = [n for n in cards if n in used and not (out / "cards" / lang / f"{n}.png").exists()]
    if missing:
        write(voice / "cards.json", {n: {"seconds": cards[n]["seconds"], "lines": card_lines(cards[n])}
                                     for n in missing})
        _step([py, str(plugin / "make_cards.py"), str(voice / "cards.json"), "--out", str(out / "cards" / lang)],
              f"the card(s) {', '.join(missing)}")
    _step([py, str(plugin / "edit_demo.py"), "voice", str(voice / "lines.json"), "--out", str(voice),
           "--readings", str(voice / "readings.json"), "--hangul-only", *VOICES[lang]], "the narrations")


def _reel_and_checks(plugin: Path, v: dict, reel: str, lang: str, out: Path) -> None:
    """One narrated reel: the plugin's reel, its audit (a failed one stops the build with the report's lines), the
    boxes of each of its pieces that has one, and its review page."""
    py, check, report = sys.executable, str(plugin / "check_demo.py"), _report(out, reel, lang)
    manifest, mp4, plan = (out / "reels" / f"{reel_file(reel, lang)}-voice{ext}" for ext in (".json", ".mp4", ".voice.json"))
    _step([py, str(plugin / "edit_demo.py"), "reel", str(manifest), "--out", str(mp4)], f"the reel {reel}", cwd=out)
    (report / "audit.json").unlink(missing_ok=True)               # an audit that ends without a report shows no old one
    done = subprocess.run([py, check, "audit", str(mp4), "--plan", str(plan), f"--tolerance={VOICE_TOLERANCE}",
                           f"--loudness={LOUDNESS}", "--out", str(report / "audit.json")])
    if done.returncode != 0:
        _stop(_audit_lines(report / "audit.json", done.returncode),
              f"problem(s) in the audit of {mp4.name} (report: {report / 'audit.json'}); the build stopped there")
    boxed = [(name, part) for take in v["reels"][reel] if take in v["clips"]
             for name, part in zip(piece_names(take, v["clips"][take]), v["clips"][take])
             if any(box_count(b.get("box")) for b in part["beats"].get(lang, []))]
    for name, part in boxed:
        _step([py, check, "boxes", str(out / "scripts" / f"{lang}-voice" / f"{name}.json"), "--raw",
               str(out / "raw" / f"{part['raw']}.webm"), "--out", str(report / "boxes" / f"{name}.json")],
              f"the piece {name} of the reel {reel}")
    boxes = [str(report / "boxes" / f"{name}.json") for name, _ in boxed]
    _step([py, check, "sheet", str(mp4), "--plan", str(plan), "--texts", str(report / "texts.json"),
           *(["--boxes", *boxes] if boxes else []), "--out", str(report)], f"the reel {reel}")
    print(f"reel {reel}: {mp4}, audit passed, review page {report / 'review.html'}")


def _step(cmd: list[str], what: str, cwd: Path | None = None) -> None:
    """One plugin step of the voiced build (cmd: the Python, the plugin's script and its arguments). A step that fails
    has said why in its own lines; the build adds one naming the step and what it was run for, and stops (exit 2)."""
    done = subprocess.run(cmd, cwd=cwd)
    if done.returncode != 0:
        script = Path(cmd[1]).name
        step = script if script == "make_cards.py" else f"{script} {cmd[2]}"
        print(f"build stopped: {step} failed for {what} (exit {done.returncode})", file=sys.stderr)
        raise SystemExit(2)


def _report(out: Path, reel: str, lang: str) -> Path:
    """The folder of a narrated reel's checks and review page."""
    return out / "reports" / f"{reel}-{lang}-voice"


def _renamed(pieces: list[dict], take: str, lang: str, logs: dict[str, list]) -> list[str]:
    """How the split renames a take's pieces: one line per silent piece whose voiced name or names differ."""
    lines, n = [], 1
    for name, part in zip(piece_names(take, pieces), pieces):
        k, captions = len(_voiced_of(part, lang, logs)), len(part["beats"].get(lang, []))
        now = [f"{take}.{i}" for i in range(n, n + k)]
        why = [f"{captions} captions"] * (captions > 1) + ["a caption that ends early"] * (k > max(1, captions))
        if now != [name]:
            lines.append(f"{name} -> {', '.join(now)}" + (f" (split: {', '.join(why)})" if why else ""))
        n += k
    return lines


def _audit_lines(report: Path, code: int) -> list[str]:
    """The problems a failed audit wrote into its report (or why there is none)."""
    try:
        return [str(p) for p in json.loads(report.read_text(encoding="utf-8"))["problems"]] or \
            [f"the audit exited {code} and its report names no problem"]
    except (OSError, ValueError, KeyError, TypeError):
        return [f"the audit exited {code} and wrote no readable report at {report}"]


def _need_raws(spec: dict, used: set[str], out: Path) -> None:
    """Every raw take and camlog the used takes are cut from is under out/raw/, or the build stops (exit 1)."""
    missing = sorted({f"raw/{p['raw']}{ext}" for t in used for p in spec["clips"][t] for ext in (".webm", ".camlog.json")
                      if not (out / "raw" / f"{p['raw']}{ext}").exists()})
    if missing:
        print(f"no raw take for {', '.join(missing)} (under {out}): record it with demo_video/scenes/record.sh",
              file=sys.stderr)
        raise SystemExit(1)


def _need_pictures(spec: dict, lang: str) -> None:
    """Every picture of the figures the reels use is under demo_video/assets/, or the build stops (exit 1) in one
    line."""
    missing = [p.name for f in FIGURES if f in used_names(spec) for p in figure_pictures(f, lang) if not p.is_file()]
    if missing:
        print(f"no picture {', '.join(missing)} under {ASSETS}: draw the architecture figures first", file=sys.stderr)
        raise SystemExit(1)


def _screen_texts(spec: dict, used: set[str], out: Path) -> dict[str, str]:
    """The text each raw take's frames showed (out/raw/<raw>.texts.txt, which record.sh writes), by the raw take's
    name; a take without that file showed no text."""
    raws = {p["raw"] for t in used for p in spec["clips"][t]}
    files = {r: out / "raw" / f"{r}.texts.txt" for r in raws}
    return {r: f.read_text(encoding="utf-8", errors="replace") for r, f in files.items() if f.is_file()}


def _stop(found: list[str], what: str) -> None:
    for line in found:
        print(line, file=sys.stderr)
    print(f"build stopped: {len(found)} {what}", file=sys.stderr)
    raise SystemExit(2)


def _plugin(needs: tuple[str, ...] = ("edit_demo.py", "make_cards.py")) -> Path:
    """The plugin's scripts folder (DEMO_VIDEO_PLUGIN) with the scripts a build needs, or the build stops (exit 2). A
    folder that lacks only check_demo.py is a plugin older than this build needs (demo-video 1.8.0: "steps" segments,
    voices and pictures in a reel, check_demo.py)."""
    import os
    folder = os.environ.get("DEMO_VIDEO_PLUGIN")
    missing = [f for f in needs if not folder or not (Path(folder) / f).is_file()]
    if missing == ["check_demo.py"]:
        print(f"DEMO_VIDEO_PLUGIN names a demo-video plugin without check_demo.py: this build needs demo-video "
              f"1.8.0 or later (\"steps\" segments, voices and pictures in a reel, check_demo.py): {PLUGIN_URL}",
              file=sys.stderr)
        raise SystemExit(2)
    if missing:
        print(f"DEMO_VIDEO_PLUGIN must name the scripts folder of the demo-video plugin ({', '.join(needs)}): "
              f"{PLUGIN_URL}", file=sys.stderr)
        raise SystemExit(2)
    return Path(folder)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="write the script files and check every text; cut nothing")
    ap.add_argument("--voice", action="store_true", help="the narrated reels, beside the silent ones")
    ap.add_argument("--lang", default="ko")
    ap.add_argument("--out", type=Path, default=OUT, help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    if a.voice:
        run_voice(SPEC, lang=a.lang, out=a.out.resolve(), check_only=a.check)
    else:
        run(SPEC, lang=a.lang, out=a.out.resolve(), check_only=a.check)


if __name__ == "__main__":
    main()
