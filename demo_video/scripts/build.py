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
the split), voice/<lang>/ (lines.json, readings.json, cards.json, the plugin's <name>.mp3 and voice.json),
reels/agent-telemetry-<reel>-<lang>-voice.json, .mp4 and .srt (and the plugin's .voice.json), reports/<reel>-<lang>-voice/
(texts.json, and the plugin's audit.json, boxes/ and review page). The cards the reels use are drawn again on every
build (voice/<lang>/cards.json, pictures in cards/<lang>/, where the silent build puts them), so that a changed card
text never sits under an old picture. The plugin's voice step calls Amazon Polly through the AWS CLI, in the region of
the environment; a line whose spoken text and voice are unchanged is not synthesized again. edit_demo.py clip,
make_cards.py, edit_demo.py voice, then per reel edit_demo.py reel, check_demo.py audit, boxes and sheet, and
edit_demo.py subtitles (the subtitle file, one cue a sentence of the narration, timed from the reel's plan) are run in
that order (a box the clip step refuses stops the build before anything is synthesized); the reel and the audit get the
thresholds VOICE_GAP, VOICE_TAIL, LOUDNESS and VOICE_TOLERANCE, and a failed audit stops the build. Any other of these
steps that fails stops it too (exit 2): the plugin's own lines say why, and one line of the build names the step and
its piece, cards or reel.
The build needs demo-video 1.8.0 or later ("steps" segments in a reel). It asks the plugin for an opaque caption box and
for highlight boxes 4 px thick (LOOK), unless the environment already sets DEMO_BEAT_BOX or DEMO_HIGHLIGHT_THICK.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import os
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
FAST = 8                                                # a run of answers that fills the screen and needs no reading
STILL = 0.5                                             # a still screen that has to be read (a prompt just sent)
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
# how the plugin draws, unless the environment already says: the caption's box opaque (the plugin's own lets the
# screen's text show through a caption; a colour with no alpha part is opaque), the highlight boxes 4 px thick (its
# 8 px strike through the rows above and below a boxed row of a terminal, whose rows lie 1 to 6 px apart)
LOOK = {"DEMO_BEAT_BOX": "0x1f6feb", "DEMO_HIGHLIGHT_THICK": "4"}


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
# the take), and so is a stretch of typing in a terminal and a screen that stands still with no narration over it. A
# box around rows of a terminal is given in pixels, measured on the take, so that its border lies between the rows.
# The pieces and captions are written from the recorded takes.
SPEC = {
    "clips": {
        # 1. 실행: the operator's terminal, deploy.py and invoke.py --all
        "10-run": [
            # deploy_typed (9.09): the command and the first lines
            piece("10-run", 7.0, 13.0, ko=[
                beat("deploy_typed", "deploy.py 하나로 두 에이전트를 AgentCore Runtime에 올립니다",
                     say="명령 하나가 코드를 올리고 에이전트마다 Runtime을 만듭니다. 화면에 버킷과 역할이 차례로 생깁니다.")]),
            # the package is uploaded and the first Runtime created (by 23); the rest of the wait is cut
            piece("10-run", 13.0, 27.0, WAIT),
            # the end of the wait, then deploy_ready (500.21)
            piece("10-run", 490.0, 500.0, WAIT),
            piece("10-run", 500.0, 505.0, ko=[
                beat("shot:deploy_ready", "두 Runtime이 모두 READY가 되어 질문을 받을 수 있습니다",
                     say="서버를 따로 준비하지 않았습니다. 두 줄 모두 READY입니다.")]),
            # invoke_typed (508.97); the camera is back on the whole terminal by 506.64
            piece("10-run", 506.7, 512.5, ko=[
                beat("invoke_typed", "평소 질문 여덟 개와 문제의 설계 질문 하나를 보냅니다",
                     say="표준 문서와 사내 코드를 함께 봐야 하는 질문은 마지막에 갑니다.")]),
            # the eight usual questions answer one after the other
            piece("10-run", 512.5, 577.0, FAST, ko=[
                beat("invoke_typed", "평소 질문은 몇 초 만에 답이 돌아옵니다", offset=14.0,
                     say="줄마다 걸린 시간과 쓴 토큰이 찍힙니다.")]),
            # the slow question runs: the start of its wait only
            piece("10-run", 577.0, 585.0, WAIT),
            # invoke_done (625.04): the slow question's row arrives; the still seconds before the camera moves are cut
            piece("10-run", 623.5, 625.8),
            # slow_row (629.14); the box is the two rows of the result
            piece("10-run", 628.9, 638.28, ko=[
                beat("shot:slow_row", "설계 질문 하나만 49.3초가 걸리고 코드 도구를 37번 부릅니다",
                     box=[0, 769, 1868, 82], what=["설계 질문의 결과 줄"],
                     say="마지막 줄을 봅니다. 답은 왔지만, 코드 에이전트의 토큰이 다른 질문보다 훨씬 많습니다.")]),
        ],
        # 2. 알아챔: the console's GenAI Observability
        "20-console": [
            # tap range_1h (12.54), agents (20.72), agents_table (25.78)
            piece("20-console", 18.4, 32.6, ko=[
                beat("shot:agents", "에이전트를 올리기만 했는데 두 에이전트의 기록이 콘솔에 모입니다",
                     say="따로 설정하지 않았는데 지난 한 시간의 세션과 토큰, 비용이 보입니다."),
                beat("shot:agents_table", "코드 에이전트가 토큰 784.3K, 비용 $1.756으로 가장 큽니다",
                     box=[30, 703, 1870, 90], what=["코드 에이전트의 두 줄"],
                     say="코드 에이전트 줄을 봅니다. 세션은 더 적은데 토큰과 비용은 훨씬 많습니다.")]),
            # tap model_invocations (35.5): Model Invocations opens; how_it_works (39.65), range_1h (42.95)
            piece("20-console", 34.5, 45.6, ko=[
                # tap#N counts the taps of the camlog: in this take tap#2 is model_invocations and tap#5 is models
                # (range_1h and how_it_works are tapped only when the page needs them, so a new take may count
                # otherwise: check these anchors against its camlog)
                beat("tap#2", "Bedrock이 직접 센 모델 호출 기록도 같은 콘솔에서 봅니다",
                     say="Model Invocations 화면은 에이전트와 따로, 모델 쪽에서 센 숫자입니다.")]),
            # the graphs of the last hour are drawn by 44.5 and the pointer rests until 48.8: those still seconds are
            # cut; tap models (49.8), the other models off, sonnet_only (56.74); the graphs are drawn again by 63
            piece("20-console", 48.6, 63.6, ko=[
                beat("tap#5", "Sonnet 5.5 모델만 골라 토큰 사용량 그래프를 봅니다",
                     say="모델 목록에서 다른 모델을 빼고, 두 에이전트가 함께 쓰는 Sonnet 모델 하나만 남깁니다. "
                         "그래프가 그 모델 하나로 다시 그려집니다.")]),
            # models (64.18), tokens_graph (69.21); the still seconds before the camera moves to the graphs are cut
            piece("20-console", 68.4, 78.32, ko=[
                beat("shot:tokens_graph", "에이전트를 실행한 시각에 입력 토큰 그래프가 가파르게 올라갑니다",
                     say="그래프의 오른쪽 끝을 봅니다. 모델 쪽 기록도 같은 시각에 토큰이 크게 늘었습니다.")]),
        ],
        # 3. 추적: CloudWatch Omni, the slow question and its trace
        "30-omni-find": [
            # cost (25.1), cost_by_agent (30.16)
            piece("30-omni-find", 24.0, 38.0, ko=[
                beat("shot:cost", "Omni의 Agent cost가 비용을 에이전트별로 나눠 보여 줍니다",
                     say="여기부터는 CloudWatch Omni입니다. 추정 비용이 흘러가는 길을 그림으로 봅니다."),
                beat("shot:cost_by_agent", "비용의 97.3%가 코드 에이전트에서 나옵니다",
                     say="굵은 띠는 코드 에이전트로 이어지고, 문서 에이전트 쪽 띠는 가늡니다. "
                         "설계 질문을 한 번 더 보낸 뒤라 합계는 콘솔에서 본 것보다 큽니다.")]),
            # traces (61.17), sorted (73.18), slowest_row (74.69)
            piece("30-omni-find", 59.0, 83.8, ko=[
                beat("shot:traces", "Agent traces는 질문 하나하나의 실행을 한 줄씩 보여 줍니다",
                     say="줄마다 질문과 답, 토큰, 걸린 시간이 있습니다."),
                # tap#5 is the first sort_tokens of this take (after agent_cost, range, agent_traces, range); a new
                # take must be checked against its camlog
                beat("tap#5", "Tokens 열로 정렬해 토큰을 많이 쓴 실행을 위로 올립니다",
                     say="Tokens 열의 머리를 눌러 큰 값부터 정렬합니다."),
                # the two rows on top are the same question, sent twice by then (18:55 and 19:26)
                beat("shot:slowest_row", "위 두 줄은 같은 설계 질문이고, 한 번에 780,535 토큰까지 씁니다",
                     box=[10, 540, 1900, 166], what=["Tokens로 정렬한 목록의 위 두 줄"],
                     say="위 두 줄의 Input 열을 봅니다. 앞에서 오래 걸린 그 설계 질문이고, 한 번 더 보내서 두 줄입니다.")]),
        ],
        "40-omni-trace": [
            # tap open_trace (28.27), detail (39.6); the still list before the tap and the still trace after the camera
            # has arrived (41.0) are cut
            piece("40-omni-trace", 26.0, 41.2, ko=[
                # tap#3 is open_trace in this take (after agent_traces and range); a new take must be checked against
                # its camlog
                beat("tap#3", "이 질문의 트레이스를 열어 한 번의 실행을 처음부터 따라갑니다",
                     say="두 번 가운데 나중 실행을 엽니다. 두 에이전트가 남긴 스팬이 한 트레이스로 이어져 있습니다.")]),
            # timeline (44.76), code_agent_bar (50.79); the box is the row of the call to the code agent
            piece("40-omni-trace", 43.4, 58.0, ko=[
                beat("shot:timeline", "겉으로는 문서 에이전트가 47.09초 내내 일한 것처럼 보입니다",
                     say="Timeline 맨 위의 긴 막대들은 문서 에이전트의 것입니다."),
                beat("shot:code_agent_bar", "그 가운데 40.95초는 코드 에이전트를 부르고 기다린 시간입니다",
                     box=[140, 374, 1640, 60], what=["코드 에이전트를 부른 줄과 그 막대"],
                     say="파란 막대를 봅니다. 코드 에이전트에게 묻고 기다린 시간이 실행의 대부분입니다.")]),
            # read_rows (61.68), chips (69.05)
            piece("40-omni-trace", 59.5, 78.16, ko=[
                beat("shot:read_rows", "코드 에이전트는 read_file로 파일을 한 번에 하나씩 읽습니다",
                     say="코드 에이전트 안에서는 모델 호출과 read_file이 번갈아 줄줄이 이어집니다."),
                beat("shot:chips", "이 실행은 47.26초 동안 779,500 토큰을 씁니다",
                     say="위쪽 칩에 이 실행의 시간과 토큰, 추정 비용이 모여 있습니다.")]),
        ],
        # 4. 원인과 수정: Claude Code finds the cause, fixes the code and deploys again
        "50-claude": [
            # cause_asked (12.42)
            piece("50-claude", 11.0, 16.0, ko=[
                beat("cause_asked", "Claude Code에게 가장 오래 걸린 트레이스와 그 원인을 묻습니다",
                     say="스팬을 표로 정리해 달라는 말도 덧붙입니다. 콘솔 대신 운영자의 터미널에서 묻습니다.")]),
            # Claude Code at work: it loads the Omni skills (by 28) and queries Omni (the answer starts at 66)
            piece("50-claude", 16.0, 60.0, WAIT, ko=[
                beat("cause_asked", "Claude Code가 Omni skills로 Omni에 직접 쿼리를 보냅니다", offset=15.6,
                     say="빨간 줄은 허용 목록에 없는 명령이 거절된 것입니다. Claude Code는 막힌 명령 대신 플러그인의 도구로 넘어갑니다.")]),
            # cause_table (76.43): the table only, zoomed; the frame never shows the answer's last lines
            piece("50-claude", 77.2, 85.0, ko=[
                beat("shot:cause_table", "Claude Code가 스팬을 표로 정리해 시간이 어디로 갔는지 보여 줍니다",
                     offset=0.8, pos="top",
                     say="가장 오래 걸린 것은 같은 질문을 다시 보낸 실행입니다. 스팬마다 횟수와 시간, 토큰이 한 줄씩 있습니다."),
                beat("shot:cause_table", "원인은 read_file로 파일을 한 개씩 37번 읽는 반복입니다", offset=5.8,
                     pos="top", box=[60, 758, 1790, 162], box_delay=0.3,
                     what=["chat 37번과 read_file 37번의 두 줄"],
                     say="아래쪽 두 줄을 봅니다. 파일 하나를 읽을 때마다 모델을 한 번씩 불렀습니다.")]),
            # fix_asked (97): the request as it stands once it is sent (98.2), until the screen scrolls (100.3)
            piece("50-claude", 98.3, 100.2, STILL, ko=[
                beat("fix_asked", "찾은 원인을 고치고 다시 배포해 달라고 요청합니다", offset=1.35,
                     box=[0, 758, 1910, 100], box_delay=0.3, what=["Claude Code에게 보낸 수정 요청"],
                     say="모든 파일을 한 번에 검색하는 도구로 바꾸고, 테스트가 통과하면 다시 배포해 달라고 적었습니다.")]),
            # Claude Code shows its change once the diff has filled the screen
            piece("50-claude", 146.6, 159.9, WAIT, ko=[
                beat("fix_asked", "Claude Code가 read_file을 search_code 도구로 바꿉니다", offset=50.0,
                     say="화면 아래쪽에서 빨간 줄이 지운 도구, 초록 줄이 새로 넣은 도구입니다.")]),
            # tests_passed (159.95), tests_line (159.98); the screen scrolls at 161.45, too soon for a box to be read
            piece("50-claude", 159.9, 163.5, ko=[
                beat("shot:tests_line", "바꾼 코드로 테스트 185개가 통과하고 실패는 없습니다",
                     say="리포의 테스트를 직접 돌렸고, 결과 줄에 실패가 없습니다.")]),
            # deploy_started (164.02): the code agent alone is deployed again (its new version is named by 176); the
            # rest of the wait is cut
            piece("50-claude", 163.6, 180.0, WAIT, ko=[
                beat("deploy_started", "테스트가 통과하자 코드 에이전트만 다시 배포합니다",
                     say="문서 에이전트는 그대로 둡니다.")]),
            # deploy_ready (416.04), ready_line (416.09); the box is the row that names version 8 and the READY row
            piece("50-claude", 414.0, 419.6, ko=[
                beat("shot:ready_line", "코드 에이전트의 새 버전 8이 READY가 됩니다",
                     box=[49, 748, 806, 53], box_delay=0.3, what=["새 버전과 READY를 알리는 두 줄"],
                     say="새 버전을 알리는 두 줄을 봅니다. READY가 되어, 고친 코드가 이제 질문을 받습니다.")]),
            # fix_done (427.37), fix_answer (427.41)
            piece("50-claude", 427.3, 436.5, ko=[
                beat("fix_done", "Claude Code가 바꾼 파일과 테스트, 배포 결과를 정리해 알려 줍니다",
                     say="답이 변경, 검증, 배포로 나뉘어 있습니다."),
                beat("shot:fix_answer", "Claude Code는 37번의 파일 읽기가 검색 한 번으로 줄어든다고 설명합니다", offset=4.0,
                     box=[14, 452, 1434, 36], box_delay=0.3, what=["바꾼 도구를 설명한 줄"],
                     say="도구를 설명한 줄을 봅니다. 키워드로 모든 파일을 한꺼번에 찾는 도구가 들어갔습니다.")]),
        ],
        # 5. 확인: the question again, Omni's Compare, the alert
        "70-rerun": [
            # rerun_typed (9.06)
            piece("70-rerun", 6.6, 12.0, ko=[
                beat("rerun_typed", "고친 뒤 같은 설계 질문을 다시 보냅니다",
                     say="이번에는 그 질문 하나만 보냅니다.")]),
            piece("70-rerun", 12.0, 26.6, WAIT),
            # rerun_done (26.85), rerun_row (26.86)
            piece("70-rerun", 26.6, 35.96, ko=[
                beat("shot:rerun_row", "이번에는 17.5초 만에 답하고 코드 도구는 1번만 부릅니다",
                     box=[0, 35, 1868, 83], what=["다시 보낸 설계 질문의 결과 줄"],
                     say="결과 줄을 봅니다. 코드 에이전트의 토큰이 처음 실행보다 훨씬 적습니다.")]),
        ],
        "71-omni-compare": [
            # tick_before (27.5), tick_after (29.66), two_rows (32.84)
            piece("71-omni-compare", 26.3, 44.5, ko=[
                # tap#3 is tick_before in this take (after agent_traces and range); a new take must be checked against
                # its camlog
                beat("tap#3", "Agent traces에서 수정 전 실행 하나와 수정 후 실행을 고릅니다",
                     say="같은 설계 질문의 트레이스 두 개에 표시합니다. 위가 고친 뒤, 아래가 고치기 전 실행입니다. "
                         "그다음 Compare를 누릅니다.")]),
            # compare (55.65), compare_numbers (61.72), compare_timelines (74.73); the numbers' caption ends at 71.41,
            # before the camera leaves the numbers (wide, 71.49) and scrolls to the timelines; the still page before the
            # numbers and the still timelines at the end (pointer_rest, 76.36) are cut
            piece("71-omni-compare", 60.5, 84.5, ko=[
                beat("shot:compare_numbers", "시간은 57.74초에서 15.43초로, 토큰은 99% 줄어듭니다",
                     box=[[588, 158, 80, 38], [1436, 158, 112, 38], [140, 390, 1040, 36], [126, 506, 1020, 38]],
                     box_dur=6.4, dur=7.75, ends_early=True,
                     what=["수정 전 실행의 시간", "수정 후 실행의 시간", "Tokens 줄", "Tool calls 줄"],
                     say="왼쪽이 수정 전, 오른쪽이 수정 후입니다. 도구 호출 수도 함께 줄었습니다."),
                beat("shot:compare_timelines", "read_file 반복이 search_code 한 번으로 바뀝니다",
                     say="아래쪽 Timeline도 나란히 봅니다. 오른쪽은 검색 한 번 뒤에 바로 답을 만듭니다.")]),
        ],
        "72-claude-alert": [
            # alert_asked (13.15)
            piece("72-claude-alert", 12.0, 17.0, ko=[
                beat("alert_asked", "Claude Code에게 코드 에이전트의 입력 토큰 경보를 만들게 합니다",
                     say="프롬프트에 기준값 20,000 토큰을 적었습니다.")]),
            piece("72-claude-alert", 17.0, 33.2, WAIT),
            # alert_done (33.3), alert_answer (33.34)
            piece("72-claude-alert", 33.2, 42.3, ko=[
                beat("shot:alert_answer", "실행 한 번의 입력 토큰이 20,000을 넘으면 경보가 CRITICAL이 됩니다",
                     box=[14, 692, 1598, 61], box_delay=0.3, what=["경보의 조건과 알림을 말한 두 줄"],
                     say="조건과 알림을 말한 두 줄을 봅니다. 알림 채널은 없고, 조건을 넘으면 경보의 상태가 바뀝니다.")]),
            # status_typed (50.05), status_shown and status_row (50.66)
            piece("72-claude-alert", 48.5, 56.0, ko=[
                beat("shot:status_row", "alert.py status로 경보의 지금 상태가 OK인 것을 봅니다",
                     box=[0, 28, 482, 25], box_delay=0.3, what=["경보의 상태 줄"],
                     say="명령 바로 아래 줄 끝의 OK를 봅니다.")]),
        ],
    },
    # a card: kicker, title, rows (sentences; "accent" = the index of the accented row); "say" is its narration
    "cards": {
        "ko": {
            "card-intro": {"seconds": 4, "kicker": "Agent Telemetry", "title": "에이전트 텔레메트리",
                           "rows": ["AgentCore Runtime에 올립니다", "CloudWatch Omni로 찾습니다", "Claude Code로 고칩니다"],
                           "say": "며칠이 몇 분이 됐습니다. 그런데 어떤 질문은 아직 느리고 비쌉니다. 그 몇 분 안을 들여다봅니다."},
            # the medians of measurements/before.json and after.json (five runs each): 47.08 s and 12.63 s, 780,422
            # and 8,261 tokens, 39 and 4 tool calls; the card shows them, its narration reads the first two
            "card-results": {"seconds": 6, "kicker": "결과", "title": "같은 설계 질문, 다섯 번씩 보낸 중앙값",
                             "rows": ["시간은 47.1초에서 12.6초로 73% 줄어듭니다",
                                      "토큰은 780,422개에서 8,261개로 99% 줄어듭니다",
                                      "도구 호출은 39번에서 4번으로 90% 줄어듭니다"],
                             "say": "고치기 전과 후에 다섯 번씩 보낸 중앙값입니다. 시간은 47초에서 12.6초로, "
                                    "토큰은 78만 개에서 8천여 개로 줄었습니다."},
            "card-closing": {"seconds": 5, "kicker": "정리", "title": "여러분의 에이전트 하나로 PoC를 시작합니다",
                             "rows": ["Runtime에 올리면 실행 기록이 남습니다", "Omni에서 느린 질문을 끝까지 따라갑니다",
                                      "Claude Code가 원인을 찾고 고칩니다"],
                             "say": "Runtime에 올리고, Omni로 찾고, Claude Code로 고쳤습니다. "
                                    "여러분의 에이전트로 시작할 수 있습니다."},
        },
    },
}

# The pictures of the architecture (demo_video/assets/<picture>-<lang>.png) and their texts per language: the intro's
# three steps (one picture and one narration sentence a step), and per chapter the same figure with that chapter's part
# dark, its kicker and title on top (the picture draws them from here).
FIGURES = {
    "fig-intro": {"steps": ["architecture-f1", "architecture-f2", "architecture-f3"],
                  "ko": {"say": ["설계 질문은 문서 에이전트에서 코드 에이전트로 넘어가고, 두 에이전트는 Amazon Bedrock의 모델을 부릅니다.",
                                 "그동안 남은 스팬은 Amazon CloudWatch로 보내져 쌓입니다.",
                                 "Claude Code는 Omni skills로 그 스팬을 조회하고, 고친 코드를 다시 배포합니다."]}},
    "fig-ch1": {"image": "chapter-1-f2", "seconds": 3,
                "ko": {"kicker": "1. 실행", "title": "에이전트를 올리기만 하면 실행 기록이 남습니다",
                       "say": "먼저 두 에이전트를 올리고 질문을 보냅니다."}},
    "fig-ch2": {"image": "chapter-2-f2", "seconds": 3,
                "ko": {"kicker": "2. 알아챔", "title": "어느 에이전트가 토큰을 많이 쓰는지 봅니다",
                       "say": "다음은 콘솔에서 에이전트들의 상태를 봅니다."}},
    "fig-ch3": {"image": "chapter-3-f2", "seconds": 3,
                "ko": {"kicker": "3. 추적", "title": "느린 질문 하나를 끝까지 따라갑니다",
                       "say": "이제 Omni에서 비싼 질문을 찾아 그 안으로 들어갑니다."}},
    "fig-ch4": {"image": "chapter-4-f2", "seconds": 3,
                "ko": {"kicker": "4. 원인과 수정", "title": "원인을 묻고 코드를 고칩니다",
                       "say": "원인은 터미널의 Claude Code에게 묻고, 수정과 배포도 맡깁니다."}},
    "fig-ch5": {"image": "chapter-5-f2", "seconds": 3,
                "ko": {"kicker": "5. 확인", "title": "전과 후를 숫자로 비교하고 경보를 겁니다",
                       "say": "고친 뒤에 정말 나아졌는지 숫자로 확인하고, 경보를 겁니다."}},
}

# a reel names takes, cards and figures
REELS = {"main": ["card-intro", "fig-intro", "fig-ch1", "10-run", "fig-ch2", "20-console", "fig-ch3", "30-omni-find",
                  "40-omni-trace", "fig-ch4", "50-claude", "fig-ch5", "70-rerun", "71-omni-compare", "72-claude-alert",
                  "card-results", "card-closing"]}
SPEC["reels"] = REELS

# how a narration speaks an on-screen name or a number, per language: the plugin's voice step replaces each name by its
# reading (the longest name first) before the text goes to the synthesizer, which then gets Hangul only. A name that no
# narration says needs no entry (say_problems names one that is missing)
READINGS: dict[str, dict[str, str]] = {"ko": {
    # numbers a narration writes in digits, as the subtitles show them, read as before
    "12.6초": "십이 점 육 초",
    "20,000": "이만",
    "47초": "사십칠 초",
    "78만": "칠십팔만",
    "8천여": "팔천여",
    "AgentCore Runtime": "에이전트코어 런타임",
    "Amazon Bedrock": "아마존 베드록",
    "Amazon CloudWatch": "아마존 클라우드워치",
    "Claude Code": "클로드 코드",
    "Compare": "컴페어",
    "CloudWatch Omni": "클라우드워치 옴니",
    "CloudWatch": "클라우드워치",
    "Input": "인풋",
    "Model Invocations": "모델 인보케이션스",
    "OK": "오케이",
    "Omni skills": "옴니 스킬스",
    "Omni": "옴니",
    "READY": "레디",
    "Runtime": "런타임",
    "Sonnet": "소넷",
    "Timeline": "타임라인",
    "Tokens": "토큰스",
    "read_file": "리드 파일",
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


def narration_problems(spec: dict, lang: str, figures: dict | None = None) -> list[str]:
    """Every narration and box of the spec and of the figures (FIGURES unless given) against the rules of the voiced
    build, one line each, naming the card, the figure or the caption (its piece as the silent build names it, and its
    text). The intro's steps carry one narration a step. A card, a figure or a caption that a reel uses and that has no
    narration is named too, one line each."""
    figures = FIGURES if figures is None else figures
    found, used, missing = [], used_names(spec), 'has no narration ("say")'
    for name, card in spec["cards"].get(lang, {}).items():
        if "say" in card:
            found += [f"{name}: {p}" for p in say_problems(card["say"], lang)]
            if name not in used:
                found.append(f"{name}: a narration on a card that no reel uses")
        elif name in used:
            found.append(f"{name}: the card {missing}")
    for name, figure in figures.items():
        say = figure.get(lang, {}).get("say")
        if say is None:
            if name in used:
                found.append(f"{name}: the figure {missing}")
            continue
        if "steps" in figure and not (isinstance(say, list) and len(say) == len(figure["steps"])):
            found.append(f"{name}: \"say\" must be a list of {len(figure['steps'])} narrations, one a step")
            continue
        for _, line in figure_lines(name, lang, figures):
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
                elif take in used:
                    found.append(f"{who}: the caption {missing}")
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

def shown_number_problems(spec: dict, lang: str, out: Path) -> list[str]:
    """number_problems for the takes the reels use whose screen text is under out/raw/ (<take>.texts.txt); a take
    without that file is not checked here (the full build checks every take)."""
    used = used_names(spec) & set(spec["clips"])
    texts = _screen_texts(spec, used, out)
    shown = [t for t in spec["clips"] if t in used and all(p["raw"] in texts for p in spec["clips"][t])]
    return number_problems({**spec, "clips": {t: spec["clips"][t] for t in shown}}, lang, texts)


def run(spec: dict, lang: str = "ko", out: Path = OUT, check_only: bool = False) -> None:
    found = problems(spec, lang)
    if found:
        _stop(found, "text(s) break the rules; nothing was written")
    found = shown_number_problems(spec, lang, out)
    if found:
        _stop(found, "caption(s) say what their takes did not show; nothing was written")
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
    without check_only the clips, the cards and the voices; the manifests; without check_only, per reel: the reel, its
    audit (a failed one stops the build), the boxes of its pieces, its review page and its subtitle file."""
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
    found += number_problems(spec, lang, _screen_texts(spec, used, out)) if plugin else \
        shown_number_problems(spec, lang, out)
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
    """The clips of a voiced spec, the pictures of the cards its reels use (drawn again every time, from the texts
    here), then the plugin's voice step (only what changed is synthesized). The clips come first: a box the clip step
    refuses stops the build before anything is synthesized."""
    voice, py = out / "voice" / lang, sys.executable
    for name, part in _pieces(v):
        _step(clip_command(plugin, name, part, lang, out, folder=f"{lang}-voice"), f"the piece {name}")
    cards, used = v["cards"][lang], used_names(v)
    drawn = [n for n in cards if n in used]
    if drawn:
        write(voice / "cards.json", {n: {"seconds": cards[n]["seconds"], "lines": card_lines(cards[n])}
                                     for n in drawn})
        _step([py, str(plugin / "make_cards.py"), str(voice / "cards.json"), "--out", str(out / "cards" / lang)],
              f"the card(s) {', '.join(drawn)}")
    _step([py, str(plugin / "edit_demo.py"), "voice", str(voice / "lines.json"), "--out", str(voice),
           "--readings", str(voice / "readings.json"), "--hangul-only", *VOICES[lang]], "the narrations")


def _reel_and_checks(plugin: Path, v: dict, reel: str, lang: str, out: Path) -> None:
    """One narrated reel: the plugin's reel, its audit (a failed one stops the build with the report's lines), the
    boxes of each of its pieces that has one, its review page, and its subtitle file (the narration's lines as
    written, one cue a sentence, timed from the reel's plan)."""
    py, check, report = sys.executable, str(plugin / "check_demo.py"), _report(out, reel, lang)
    manifest, mp4, plan, srt = (out / "reels" / f"{reel_file(reel, lang)}-voice{ext}"
                                for ext in (".json", ".mp4", ".voice.json", ".srt"))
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
    _step([py, str(plugin / "edit_demo.py"), "subtitles", str(plan), "--lines", str(out / "voice" / lang / "lines.json"),
           "--out", str(srt)], f"the reel {reel}")
    print(f"reel {reel}: {mp4}, audit passed, review page {report / 'review.html'}, subtitles {srt.name}")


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
    for name, value in LOOK.items():                  # the plugin reads them when its scripts start
        os.environ.setdefault(name, value)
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
