"""The demo's AWS architecture: one layout for every picture of the video (and the README and the deck).

    python3 $CLOUD_DIAGRAM_PYGEN/build.py demo_video/diagram --out demo_video/out/diagram --langs ko --strict --png --frames

The cloud-diagram plugin's generator runs this file (it puts awsdiag on sys.path). It writes
  architecture-ko            the full figure, and architecture-f1..f3-ko: the three flows of the intro, one a step
                             (the current flow as drawn, the earlier ones faint, the later ones left out);
  chapter-<n>-ko, -f1, -f2   the same figure for chapter n: in frame 2 the chapter's places are drawn and the rest faint,
                             with the chapter's kicker and title (FIGURES of demo_video/scripts/build.py) in the top band.
The video uses architecture-ko, architecture-f1..f3-ko and chapter-<n>-f2-ko (copied to demo_video/assets/).

Layout (canvas 1152 x 648, 16:9: names land at 30 px in a 1920 x 1080 frame; the top 56 px is the title band):

    band     4. 원인과 수정   원인을 묻고 코드를 고칩니다
                                                     [Claude Code]─────┐
                                                           │⑥          │
             ┏ AWS 클라우드 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
             ┃ ┌ AgentCore Runtime ─────────────────────────────┐      │⑤       ┃
  [엔지니어]──①──────▶[문서 에이전트]──②──▶[코드 에이전트]       │      │        ┃
             ┃ └──────────────│───────────────────│─────│────────┘      │        ┃
             ┃               ③│        ┌──────────┘     │④              │        ┃
             ┃         [Amazon Bedrock]       ┌ Amazon CloudWatch ──────▼──────┐  ┃
             ┃                                │ [GenAI Observability] [Omni]   │  ┃
"""
import importlib.util
from pathlib import Path

from awsdiag import ACCENT, INK, SANS, Canvas, T, esc, text_w

W, H = 1152, 648
NH = 64                                   # node height: a 32 px icon
BAND = 56                                 # the title band at the top, left empty in the full figure
FOCUS = {1: {"engineer", "doc_agent", "code_agent", "bedrock", "s1", "s2", "s3"}, 2: {"genai_obs", "s4"},
         3: {"omni"}, 4: {"claude_code", "code_agent", "s5", "s6"}, 5: {"omni", "code_agent"}}
# the intro builds the figure in three steps, one flow a step: each element's frame in the full figure
FRAME = {"engineer": 1, "doc_agent": 1, "code_agent": 1, "bedrock": 1, "s1": 1, "s2": 1, "s3": 1,
         "genai_obs": 2, "s4": 2, "omni": 3, "claude_code": 3, "s5": 3, "s6": 3}
VIDEO_BUILD = Path(__file__).resolve().parents[1] / "scripts" / "build.py"


def _video_build():
    """demo_video/scripts/build.py as the module video_build (the generator has its own build.py: no `import build`)."""
    spec = importlib.util.spec_from_file_location("video_build", VIDEO_BUILD)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _framed_step(c: Canvas, n: int, x, y, *, flow: str, title: str, side: str, frames: int) -> None:
    """step() with frames=: a badge and its title join the frame of their connector (step() itself takes no frames)."""
    mark = len(c.overlay)
    c.step(n, x, y, flow=flow, title=title, side=side)
    c._frame_tail(c.overlay, mark, frames)


def draw(lang: str, slug: str, focus: set[str] | None = None, heading: tuple[str, str] | None = None) -> Canvas:
    """The figure. focus None: frames 1-3 are the three flows; focus given: the focus in frame 2, the rest in frame 1."""
    t = lambda ko, en: T(lang, ko, en)  # noqa: E731
    fr = (lambda k: FRAME[k]) if focus is None else (lambda k: 2 if k in focus else 1)  # noqa: E731
    c = Canvas(W, H, slug, t("에이전트 텔레메트리 데모의 구성", "The agent telemetry demo"),
               t("엔지니어의 질문이 AgentCore Runtime의 두 에이전트와 Amazon Bedrock을 지나고, 스팬이 Amazon CloudWatch에 "
                 "쌓이며, Claude Code가 CloudWatch Omni로 원인을 찾아 코드 에이전트를 고칩니다",
                 "A user's question passes the document agent and the code agent on AgentCore Runtime and Amazon Bedrock, "
                 "their spans reach Amazon CloudWatch, and Claude Code finds the cause with CloudWatch Omni and fixes the code agent"),
               lang, target="video")
    c.flow("ask", t("질문 처리", "Answer a question"), "blue")
    c.flow("spans", t("텔레메트리 전송", "Send telemetry"), "green")
    c.flow("fix", t("원인 조회와 수정", "Find the cause and fix"), "orange")

    # ---- groups: always drawn
    c.zone(172, 184, 948, 416, t("AWS 클라우드", "AWS Cloud"), kind="cloud")
    c.zone(196, 224, 700, 128, "Amazon Bedrock AgentCore Runtime", icon="AgentCore")
    c.zone(524, 448, 572, 128, "Amazon CloudWatch", icon="CloudWatch")

    # ---- nodes (x, y, w): row 1 at y 264 (engineer and the agents), row 2 at y 488 (Bedrock and CloudWatch), Claude Code on top
    eng = (16, 264, 132); doc = (348, 264, 176); code = (696, 264, 176); bed = (300, 488, 220)
    gen = (548, 488, 240); omni = (828, 488, 244); cc = (620, 72, 300)
    c.node(*eng[:2], eng[2], NH, t("엔지니어", "User"), icon="User", kind="input", frames=fr("engineer"))
    c.node(*doc[:2], doc[2], NH, t("문서 에이전트", ["Document", "agent"]), t("표준 문서 조회", "Looks up specs"),
           icon="AgentCoreRuntime", frames=fr("doc_agent"))
    c.node(*code[:2], code[2], NH, t("코드 에이전트", "Code agent"), t("사내 코드 조회", "Looks up code"),
           icon="AgentCoreRuntime", frames=fr("code_agent"))
    c.node(*bed[:2], bed[2], NH, "Amazon Bedrock", "Claude Sonnet 5.5", icon="Bedrock", frames=fr("bedrock"))
    c.node(*gen[:2], gen[2], NH, "GenAI Observability", t("에이전트별 토큰과 비용", "Tokens, cost per agent"),
           icon="monitoring", frames=fr("genai_obs"))
    c.node(*omni[:2], omni[2], NH, "CloudWatch Omni", t("트레이스 추적, 비교, 경보", "Trace, compare, alert"),
           icon="search", frames=fr("omni"))
    c.node(*cc[:2], cc[2], NH, "Claude Code", t("aws-core 플러그인 (Omni skills)", "aws-core plugin (Omni skills)"),
           icon="terminal", kind="input", frames=fr("claude_code"))

    row1 = 264 + NH // 2                                  # 296: the centre line of row 1
    doc_r, code_l, code_b = doc[0] + doc[2], code[0], 264 + NH
    bed_top, bed_b = 488, 488 + NH
    zone_b = 224 + 128                                    # 352: the bottom of the AgentCore Runtime group
    cw_top = 448

    # ① 설계 질문 전달: engineer → docs agent
    c.path(c.hline(eng[0] + eng[2], row1, doc[0]), flow="ask", frames=fr("s1"))
    _framed_step(c, 1, 268, row1, flow="ask", title=t("설계 질문 전달", "Send question"), side="above", frames=fr("s1"))
    # ② 코드 에이전트 호출: docs agent → code agent
    c.path(c.hline(doc_r, row1, code_l), flow="ask", frames=fr("s2"))
    _framed_step(c, 2, (doc_r + code_l) // 2, row1, flow="ask", title=t("코드 에이전트 호출", "Call code agent"),
                 side="above", frames=fr("s2"))
    # ③ 모델 호출: both agents → Amazon Bedrock (into its top, 76 px apart; the code agent's line runs above the CloudWatch group)
    c.path(c.vline(380, code_b, bed_top), flow="ask", frames=fr("s3"))
    c.path(c.elbow_vhv(736, code_b, 456, bed_top, mid=416), flow="ask", frames=fr("s3"))
    _framed_step(c, 3, 380, 384, flow="ask", title=t("모델 호출", "Call model"), side="left", frames=fr("s3"))
    # ④ 스팬 전송: the AgentCore Runtime group → the Amazon CloudWatch group
    c.path(c.vline(816, zone_b, cw_top), flow="spans", frames=fr("s4"))
    _framed_step(c, 4, 816, 392, flow="spans", title=t("스팬 전송", "Send spans"), side="right", frames=fr("s4"))
    # ⑤ 스팬 조회: Claude Code → CloudWatch Omni (down the right side, past the AgentCore Runtime group)
    c.path(c.L_hv(cc[0] + cc[2], 72 + NH // 2, 960, omni[1]), flow="fix", frames=fr("s5"))
    _framed_step(c, 5, 960, 296, flow="fix", title=t("스팬 조회", "Query spans"), side="right", frames=fr("s5"))
    # ⑥ 수정본 배포: Claude Code → code agent (straight down into its top)
    cx = code[0] + code[2] // 2
    c.path(c.vline(cx, 72 + NH, 264), flow="fix", frames=fr("s6"))
    _framed_step(c, 6, cx, 160, flow="fix", title=t("수정본 배포", "Deploy fix"), side="left", frames=fr("s6"))

    if heading:                                           # the chapter's kicker and title in the top band: always drawn
        kicker, title = heading
        c.overlay.append(f'<text x="24" y="40" fill="{ACCENT}" font-size="24" font-weight="700" font-family="{SANS}">{esc(kicker)}</text>')
        tx = 24 + round(text_w(kicker, 24)) + 16
        c.overlay.append(f'<text x="{tx}" y="40" fill="{INK}" font-size="24" font-weight="700" font-family="{SANS}">{esc(title)}</text>')
    return c


def build(lang: str) -> list[tuple[str, Canvas]]:
    figures = _video_build().FIGURES
    out = [("architecture", draw(lang, "architecture"))]
    for n in range(1, 6):
        if lang != "ko" and lang not in figures[f"fig-ch{n}"]:      # the chapter pictures are the Korean video's only
            continue
        texts = figures[f"fig-ch{n}"][lang]               # a missing Korean entry still fails loudly
        out.append((f"chapter-{n}", draw(lang, f"chapter-{n}", FOCUS[n], (texts["kicker"], texts["title"]))))
    return out
