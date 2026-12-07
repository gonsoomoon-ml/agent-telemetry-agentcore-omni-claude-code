"""The demo video's build script (demo_video/scripts/build.py) and take recorder (demo_video/scenes/record.sh): the
texts follow the plugin's rules, the cards and chapters are the script's, the architecture figures sit in the reel, a
caption's numbers come from its take's screen, and the demo itself never depends on the video folder."""
import copy
import importlib.util
import json
import os
import re
import stat
import struct
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
VIDEO = REPO / "demo_video"
BUILD = VIDEO / "scripts" / "build.py"
SCENES = VIDEO / "scenes"
if not BUILD.exists(): pytest.skip("no demo_video folder in this checkout", allow_module_level=True)   # the demo stands without the video
OK = "에이전트가 질문에 답합니다"                         # a caption that keeps every rule


def _load():
    """demo_video/scripts/build.py as a module (it is a script, not a package)."""
    spec = importlib.util.spec_from_file_location("demo_video_build", BUILD)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


build = _load()


def _load_tool(name: str):
    """A script of demo_video/tools/ as a module."""
    spec = importlib.util.spec_from_file_location(f"demo_video_{name}", VIDEO / "tools" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


console_login = _load_tool("console_login")


def spec_with_one_caption(take: str, text: str, n: int = 1) -> dict:
    """The build's SPEC with one piece of `take` that carries `text` as its caption, `n` times."""
    spec = copy.deepcopy(build.SPEC)
    spec["clips"][take] = [build.piece(take, 0.0, 10.0, ko=[build.beat("shot:wide", text)] * n)]
    return spec


def _refused(spec, tmp_path):
    """The build stops before it writes anything (exit 2)."""
    with pytest.raises(SystemExit) as stop:
        build.run(spec, lang="ko", out=tmp_path / "out", check_only=True)
    assert stop.value.code == 2
    assert not (tmp_path / "out").exists()


# ------------------------------------------------------------------------------------- the rules of every text

def test_a_caption_over_45_characters_stops_the_build(tmp_path, capsys):
    text = "에이전트를 Runtime에 올리기만 하면 질문마다 실행 기록이 남고 그 기록을 콘솔에서 바로 봅니다"
    assert len(text) > 45
    _refused(spec_with_one_caption("10-run", text), tmp_path)
    err = capsys.readouterr().err
    assert text in err and "45" in err
    build.run(spec_with_one_caption("10-run", OK), lang="ko", out=tmp_path / "ok", check_only=True)
    assert (tmp_path / "ok" / "scripts" / "ko" / "10-run.1.json").exists()


def test_a_caption_anchored_to_raw_seconds_stops_the_build(tmp_path, capsys):
    spec = spec_with_one_caption("10-run", OK)
    spec["clips"]["10-run"][0]["beats"]["ko"][0]["at"] = 12.5
    _refused(spec, tmp_path)
    err = capsys.readouterr().err
    assert OK in err and "raw seconds" in err


@pytest.mark.parametrize("bad", ["—", "·", "→"])
def test_a_caption_with_a_middle_dot_dash_or_arrow_stops_the_build(tmp_path, capsys, bad):
    text = f"질문이 들어오면 {bad} 에이전트가 답합니다"
    _refused(spec_with_one_caption("10-run", text), tmp_path)
    assert text in capsys.readouterr().err


@pytest.mark.parametrize("text", ["에이전트가 질문에 답", "에이전트가 질문에 답한다", "에이전트가 답합니다. 그리고 끝납니다",
                                  "에이전트가 답할까요?"])
def test_a_caption_that_is_not_hamnida_style_stops_the_build(tmp_path, capsys, text):
    _refused(spec_with_one_caption("10-run", text), tmp_path)
    assert text in capsys.readouterr().err


@pytest.mark.parametrize("text", ["4배속으로 배포가 끝납니다", "배포를 4x로 빠르게 봅니다", "이 녹화에서는 배포를 다시 하지 않았습니다"])
def test_a_caption_with_a_speed_label_or_a_recording_note_stops_the_build(tmp_path, capsys, text):
    _refused(spec_with_one_caption("10-run", text), tmp_path)
    assert text in capsys.readouterr().err


def test_a_size_is_not_a_speed_label(tmp_path):
    build.run(spec_with_one_caption("10-run", "화면은 1920 x 1080 크기입니다"), lang="ko", out=tmp_path / "ok",
              check_only=True)


def test_a_chapter_over_its_caption_budget_stops_the_build(tmp_path, capsys):
    # 1. 실행 may carry five captions; a sixth is refused, and so is a sixth of 5. 확인 spread over its takes
    build.run(spec_with_one_caption("10-run", OK, n=5), lang="ko", out=tmp_path / "ok", check_only=True)
    _refused(spec_with_one_caption("10-run", OK, n=6), tmp_path)
    assert "1. 실행" in capsys.readouterr().err
    spec = spec_with_one_caption("70-rerun", OK, n=4)
    spec["clips"]["72-claude-alert"] = [build.piece("72-claude-alert", 0.0, 10.0, ko=[build.beat("shot:wide", OK)] * 5)]
    _refused(spec, tmp_path)
    assert "5. 확인: 9 captions" in capsys.readouterr().err


def test_a_key_the_build_does_not_know_on_a_caption_or_a_card_stops_the_build(tmp_path, capsys):
    spec = spec_with_one_caption("10-run", OK)
    spec["clips"]["10-run"][0]["beats"]["ko"][0]["durr"] = 3
    assert [p for p in build.problems(spec, "ko") if "'durr'" in p] == build.problems(spec, "ko") != []
    _refused(spec, tmp_path)
    assert "the key 'durr'" in capsys.readouterr().err
    spec = copy.deepcopy(build.SPEC)
    spec["cards"]["ko"]["card-closing"]["sya"] = "끝입니다"
    assert len(build.problems(spec, "ko")) == 1 and "'sya'" in build.problems(spec, "ko")[0]


def test_a_reel_that_names_something_undefined_stops_the_build(tmp_path, capsys):
    spec = copy.deepcopy(build.SPEC)
    spec["reels"] = {"main": [*build.REELS["main"], "99-nowhere"]}
    _refused(spec, tmp_path)
    assert "99-nowhere" in capsys.readouterr().err


# ------------------------------------------------------------------------------------- this video's script

def test_chapters_and_budget():
    assert build.BUDGET == {0: 3, 1: 5, 2: 6, 3: 12, 4: 14, 5: 8}
    assert [build.chapter(t) for t in ("10-run", "20-console", "30-omni-find", "40-omni-trace", "50-claude",
                                       "70-rerun", "71-omni-compare", "72-claude-alert")] == [1, 2, 3, 3, 4, 5, 5, 5]


def test_cards_are_the_script():
    cards = build.SPEC["cards"]["ko"]
    assert cards["card-intro"]["title"] == "에이전트 텔레메트리"
    assert cards["card-intro"]["rows"] == ["AgentCore Runtime에 올립니다", "CloudWatch Omni로 찾습니다", "Claude Code로 고칩니다"]
    assert cards["card-closing"]["title"] == "여러분의 에이전트 하나로 PoC를 시작합니다"
    assert build.FIGURES["fig-ch3"]["ko"]["title"] == "느린 질문 하나를 끝까지 따라갑니다"
    assert build.problems(build.SPEC, "ko") == []


def test_the_architecture_is_in_the_reel_as_steps_and_chapter_pictures():
    reel = build.REELS["main"]
    assert reel[:3] == ["card-intro", "fig-intro", "fig-ch1"] and reel[-1] == "card-closing"
    assert [n for n in reel if n.startswith("fig-ch")] == [f"fig-ch{i}" for i in range(1, 6)]
    steps = build.figure_segments("fig-intro", "ko", voiced=False)[0]["steps"]
    assert [Path(p).name for p in steps] == [f"architecture-f{i}-ko.png" for i in (1, 2, 3)]
    assert Path(build.figure_segments("fig-ch2", "ko", voiced=False)[0]["image"]).name == "chapter-2-f2-ko.png"


def test_a_figure_segment_has_the_plugins_shape_and_its_voices_only_in_the_voiced_build():
    intro, = build.figure_segments("fig-intro", "ko", voiced=False)
    assert set(intro) == {"steps", "seconds", "dissolve"} and (intro["seconds"], intro["dissolve"]) == (4, 0.25)
    voiced, = build.figure_segments("fig-intro", "ko", voiced=True)
    assert voiced["voices"] == [f"voice/ko/fig-intro.{i}.mp3" for i in (1, 2, 3)] and voiced["voice_at"] == 0.3
    ch1, = build.figure_segments("fig-ch1", "ko", voiced=False)
    assert set(ch1) == {"image", "seconds"} and ch1["seconds"] == 3
    figures = copy.deepcopy(build.FIGURES)
    figures["fig-ch1"]["ko"]["say"] = "일장은 실행입니다."
    said, = build.figure_segments("fig-ch1", "ko", voiced=True, figures=figures)
    assert said["voice"] == "voice/ko/fig-ch1.mp3"
    # the main reel's manifest puts the figure's segment where the reel names it
    segments = build.reel_manifest(build.SPEC, "main", "ko")["segments"]
    assert segments[0] == {"file": "cards/ko/card-intro.mp4"} and segments[1] == intro and segments[2] == ch1


def test_a_figure_text_follows_the_caption_rules():
    spec = copy.deepcopy(build.SPEC); figures = copy.deepcopy(build.FIGURES)
    figures["fig-ch1"]["ko"]["title"] = "가" * 46
    assert len(build.problems(spec, "ko", figures=figures)) == 1


def test_a_number_the_take_did_not_show_stops_the_build():
    spec = spec_with_one_caption("40-omni-trace", "코드 에이전트 호출이 47초 중 40초를 씁니다")
    assert build.number_problems(spec, "ko", {"40-omni-trace": "Duration 47.2 s ... 40.1 s"}) == []
    assert len(build.number_problems(spec, "ko", {"40-omni-trace": "Duration 26.5 s ... 15.4 s"})) == 1
    # a number with a thousands separator is one number; a take without its screen's text shows no number
    spec = spec_with_one_caption("20-console", "코드 에이전트가 1,234 토큰을 씁니다")
    assert build.number_problems(spec, "ko", {"20-console": "Tokens 1,234"}) == []
    assert len(build.number_problems(spec, "ko", {})) == 1


def test_the_check_writes_the_script_files_and_prints_the_reels_length(tmp_path):
    r = subprocess.run([sys.executable, str(BUILD), "--check", "--out", str(tmp_path / "out")],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "reels: main " in r.stdout
    assert (tmp_path / "out" / "reels" / "agent-telemetry-main-ko.json").exists()
    assert (tmp_path / "out" / "cards" / "ko" / "cards.json").exists()
    r = subprocess.run([sys.executable, str(BUILD), "--voice", "--check", "--out", str(tmp_path / "out")],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    assert (tmp_path / "out" / "reels" / "agent-telemetry-main-ko-voice.json").exists()


def test_a_build_without_the_figures_pictures_stops_in_one_line(tmp_path, monkeypatch, capsys):
    plugin = tmp_path / "plugin"
    plugin.mkdir()
    for f in ("edit_demo.py", "make_cards.py"):
        (plugin / f).write_text("raise SystemExit(9)\n")
    monkeypatch.setenv("DEMO_VIDEO_PLUGIN", str(plugin))
    monkeypatch.setattr(build, "ASSETS", tmp_path / "assets")
    with pytest.raises(SystemExit) as stop:
        build.run(build.SPEC, lang="ko", out=tmp_path / "out")
    err = capsys.readouterr().err
    assert stop.value.code == 1 and len(err.strip().splitlines()) == 1
    assert "architecture-f1-ko.png" in err and "chapter-5-f2-ko.png" in err


def test_the_demo_does_not_depend_on_the_video_folder():
    for path in list((REPO / "telemetry_demo").glob("*.py")) + list((REPO / "scripts").glob("*.py")) + list((REPO / "agents").rglob("*.py")):
        assert "demo_video" not in path.read_text(), path


# ------------------------------------------------------------------------------------- the take recorder

PRIVATE_ENV = ("DEMO_VIDEO_OUT", "DEMO_PRIVATE_WORDS", "DEMO_PRIVATE_WORDS_FILE", "DEMO_VIDEO_PLUGIN", "PLAYWRIGHT_ROOT",
               "OMNI_HOST")


def isolated(tmp_path, **extra) -> dict:
    """The environment for record.sh and check_texts.sh in a test: the output folder (raw/, session/, the words file)
    under tmp_path, so that no test reads the real words file or session or moves a real take; nothing private from
    the caller's shell."""
    out = tmp_path / "out"
    (out / "session").mkdir(parents=True, exist_ok=True)
    env = {k: v for k, v in os.environ.items() if k not in PRIVATE_ENV}
    return {**env, "DEMO_VIDEO_OUT": str(out), **extra}


def fake_tools(tmp_path) -> dict:
    """A stand-in plugin folder (an empty record_demo.mjs) and Playwright root, for a run that must stop before them."""
    plugin = tmp_path / "plugin"; plugin.mkdir(exist_ok=True); (plugin / "record_demo.mjs").write_text("")
    (tmp_path / "pw" / "node_modules" / "playwright").mkdir(parents=True, exist_ok=True)
    return {"DEMO_VIDEO_PLUGIN": str(plugin), "PLAYWRIGHT_ROOT": str(tmp_path / "pw")}

def test_the_video_outputs_are_git_ignored():
    for path in ("demo_video/out/raw/10-run.webm", "demo_video/out/session/state.json"):
        assert subprocess.run(["git", "check-ignore", "-q", path], cwd=REPO).returncode == 0, path


def test_record_sh_refuses_bad_usage_an_unknown_take_or_a_missing_tool_before_recording(tmp_path):
    rec = SCENES / "record.sh"
    assert os.access(rec, os.X_OK)
    env = isolated(tmp_path)
    run = lambda *a, **e: subprocess.run([str(rec), *a], capture_output=True, text=True, env=env | e, timeout=30)
    usage = "usage: demo_video/scenes/record.sh <take> [max seconds] [--lang ko]\n"
    assert (run().returncode, run().stdout) == (2, usage)
    assert run("10-run", "120", "x").stdout == usage and run("10-run", "--lang").stdout == usage
    for take in ("99-nowhere", "../lib", "lib"):
        r = run(take)
        assert r.returncode == 2 and r.stdout.startswith(f"no take '{take}'"), take


def test_the_text_check_finds_an_account_id_an_address_or_a_key_id_and_prints_only_the_line_and_the_kind(tmp_path):
    check = SCENES / "lib" / "check_texts.sh"
    texts = tmp_path / "take.texts.txt"
    env = isolated(tmp_path)
    run = lambda: subprocess.run([str(check), str(texts)], capture_output=True, text=True, timeout=30, env=env)
    texts.write_text("== 1.0 shell\nids 123456789012,234567890123 here\n")
    r = run()
    assert (r.returncode, r.stdout) == (1, "2: 12-digit number\n")
    texts.write_text("== 1.0 shell\nwrite to someone@example.com\n")
    r = run()
    assert (r.returncode, r.stdout) == (1, "2: e-mail address\n")
    key = "AKIA" + "ABCDEFGHIJ012345"                  # made up, put together here so no file holds a key's shape
    texts.write_text(f"== 1.0 shell\naws_access_key_id = {key}\n")
    r = run()
    assert (r.returncode, r.stdout) == (1, "2: access key ID\n")
    texts.write_text("== 1.0 shell\n운영자 $ ls\n")
    r = run()
    assert (r.returncode, r.stdout) == (
        0, "texts: no account number, e-mail address, access key ID, host name or private word in 1 screens\n")


def run_check(tmp_path, text, words=""):
    f = tmp_path / "t.txt"; f.write_text(text)
    return subprocess.run(["bash", str(REPO / "demo_video/scenes/lib/check_texts.sh"), str(f)],
                          env=isolated(tmp_path, DEMO_PRIVATE_WORDS=words), capture_output=True, text=True)


@pytest.mark.parametrize("text", ["Account 123456789012", "space 1234-5678-9012", "mail a.b@example.com", "role demo-recorder"])
def test_private_text_fails_the_take(tmp_path, text):
    r = run_check(tmp_path, f"ok line\n{text}\n", words="demo-recorder")
    assert r.returncode == 1 and r.stdout.splitlines()[0].startswith("2: ") and text.split()[-1] not in r.stdout


def test_clean_text_passes(tmp_path):
    assert run_check(tmp_path, "Total tokens 68.6K\nDuration 26.47 s\n", words="demo-recorder").returncode == 0


def test_private_words_can_come_from_a_file(tmp_path):
    words = tmp_path / "private-words.txt"; words.write_text("demo-recorder\n")
    texts = tmp_path / "t.txt"; texts.write_text("ok line\nrole demo-recorder\n")
    r = subprocess.run(["bash", str(REPO / "demo_video/scenes/lib/check_texts.sh"), str(texts)], capture_output=True, text=True,
                       env=isolated(tmp_path, DEMO_PRIVATE_WORDS_FILE=str(words)))
    assert r.returncode == 1 and r.stdout.splitlines()[0].startswith("2: ") and "demo-recorder" not in r.stdout


def test_private_words_match_whatever_the_case(tmp_path):
    r = run_check(tmp_path, "ok line\nrole Demo-Recorder\n", words="demo-recorder")
    assert (r.returncode, r.stdout) == (1, "2: private word\n")


def test_record_sh_does_not_film_the_console_or_omni_without_a_private_word(tmp_path):
    env = isolated(tmp_path, **fake_tools(tmp_path))                 # no words file in the folder
    for take in ("00-probe-console", "01-probe-omni"):
        r = subprocess.run([str(SCENES / "record.sh"), take], capture_output=True, text=True, env=env, timeout=30)
        assert r.returncode == 1 and "private-words.txt" in r.stdout and "no private word" in r.stdout, take


def test_a_trace_id_with_12_digits_in_a_row_passes_but_the_digits_alone_fail(tmp_path):
    trace = "6b16b" + "123456789012" + "be4055ce9a94311"              # 32 hex, exactly 12 digits between letters
    assert len(trace) == 32
    assert run_check(tmp_path, f"ok line\ntrace {trace} OK\n").returncode == 0
    r = run_check(tmp_path, "ok line\naccount 123456789012\n")
    assert (r.returncode, r.stdout) == (1, "2: 12-digit number\n")


def test_the_account_number_as_a_private_word_is_found_inside_a_hex_token(tmp_path):
    r = run_check(tmp_path, "ok line\ntrace 6b16b123456789012be4055ce9a94311\n", words="123456789012")
    assert (r.returncode, r.stdout) == (1, "2: private word\n")


def test_record_sh_does_not_film_the_console_without_the_account_number_in_the_words_file(tmp_path):
    env = isolated(tmp_path, **fake_tools(tmp_path))
    (tmp_path / "out" / "session" / "private-words.txt").write_text("demo-recorder\n")
    r = subprocess.run([str(SCENES / "record.sh"), "00-probe-console"], capture_output=True, text=True, env=env, timeout=30)
    assert r.returncode == 1 and "account number (12 digits)" in r.stdout and "demo-recorder" not in r.stdout


def _listing(folder: Path) -> list:
    return sorted((str(f.relative_to(folder)), f.stat().st_size) for f in folder.rglob("*") if f.is_file()) if folder.exists() else []


def test_record_sh_works_only_in_its_output_folder_and_never_on_the_real_takes(tmp_path):
    real = _listing(VIDEO / "out" / "raw")
    env = isolated(tmp_path, **fake_tools(tmp_path))
    out = tmp_path / "out"
    take = out / "raw" / "00-probe-console.webm"; take.parent.mkdir(parents=True); take.write_bytes(b"a take")
    words = out / "session" / "private-words.txt"
    words.write_text("demo-recorder\n")                               # no account number: refused
    r = subprocess.run([str(SCENES / "record.sh"), "00-probe-console"], capture_output=True, text=True, env=env, timeout=30)
    assert r.returncode == 1 and take.read_bytes() == b"a take" and not (out / "raw" / "old").exists()
    # every check passed (stand-in words and session): the take recorded before moves aside, in this folder only
    words.write_text("demo-recorder\n123456789012\n")
    (out / "session" / "state.json").write_text('{"cookies": [], "origins": [], "omni": "https://omni.example.com"}')
    r = subprocess.run([str(SCENES / "record.sh"), "00-probe-console"], capture_output=True, text=True, env=env, timeout=30)
    assert r.returncode == 1 and "no camlog" in r.stdout                # the stand-in recorder writes nothing
    assert not take.exists() and len(list((out / "raw" / "old").glob("00-probe-console-*.webm"))) == 1
    assert _listing(VIDEO / "out" / "raw") == real


# A stand-in recorder: writes what record_demo.mjs writes for a take (camlog with --url and a page load of the
# session's Omni origin, the two text files, a video and an error picture) and prints a page load, as the FAKE_*
# variables say. All values are invented.
FAKE_RECORDER = """
import fs from 'node:fs';
const a = process.argv, opt = n => a[a.indexOf(n) + 1], out = opt('--out'), name = opt('--name');
const ok = process.env.FAKE_OK !== 'no', skip = process.env.FAKE_SKIP || '';
const page = JSON.parse(fs.readFileSync(process.env.DEMO_VIDEO_OUT + '/session/state.json', 'utf8')).omni + '/home/';
console.log(`[1.0s] load ${page} for 123456789012 (1234-5678-9012) someone-private`);
const camlog = JSON.stringify({ name, url: opt('--url'), ok, errors: [], duration_s: 2,
  log: [{ t: 1, kind: 'load', url: page }, { t: 1.5, kind: 'shot', key: 'wide' }] });
fs.writeFileSync(`${out}/${name}.camlog.json`, process.env.FAKE_CAMLOG === 'truncated' ? camlog.slice(0, 40) : camlog);
const shown = process.env.FAKE_TEXT || 'Total traces 18', frameShown = process.env.FAKE_FRAMETEXT || 'Total traces 18';
if (!skip.includes('texts')) fs.writeFileSync(`${out}/${name}.texts.txt`, `== 1.5 wide\\n${shown}\\n`);
if (!skip.includes('frametext')) fs.writeFileSync(`${out}/${name}.frametext.txt`, `== 1.5 wide\\n${frameShown}\\n`);
fs.writeFileSync(`${out}/${name}.webm`, 'video');
if (!ok) fs.writeFileSync(`${out}/${name}.error.png`, 'picture');
process.exit(ok ? 0 : 1);
"""
FAKE_HOST, FAKE_ORIGIN = "omni-main.example.com", "https://someone-private.example.com"


def private_take(tmp_path, **extra) -> dict:
    """isolated() for a console or omni take that passes record.sh's checks with the stand-in recorder."""
    env = isolated(tmp_path, **fake_tools(tmp_path), OMNI_HOST=FAKE_HOST, **extra)
    (tmp_path / "plugin" / "record_demo.mjs").write_text(FAKE_RECORDER)
    session = tmp_path / "out" / "session"
    (session / "private-words.txt").write_text("someone-private\n123456789012\n1234-5678-9012\n")
    (session / "state.json").write_text(json.dumps({"cookies": [], "origins": [], "omni": FAKE_ORIGIN}))
    return env


def run_take(take, tmp_path, **extra):
    """record.sh <take> with the stand-in recorder, all under tmp_path."""
    env = private_take(tmp_path, **extra)
    return subprocess.run([str(SCENES / "record.sh"), take], capture_output=True, text=True, env=env, timeout=60)


def test_a_take_writes_no_omni_host_or_private_value_to_its_camlog_or_its_output(tmp_path):
    r = run_take("01-probe-omni", tmp_path)
    camlog = (tmp_path / "out" / "raw" / "01-probe-omni.camlog.json").read_text()
    assert r.returncode == 0, r.stdout
    for value in (FAKE_HOST, "someone-private", "123456789012", "1234-5678-9012"):
        assert value not in camlog and value not in r.stdout, value
    assert "<omni>" in r.stdout and json.loads(camlog)["log"][0]["url"].startswith("https://<omni>")


@pytest.mark.parametrize("take", ["00-probe-console", "01-probe-omni"])
def test_a_failed_console_or_omni_take_keeps_no_video_and_no_error_picture(tmp_path, take):
    r = run_take(take, tmp_path, FAKE_OK="no")
    raw = tmp_path / "out" / "raw"
    assert r.returncode == 1 and not list(raw.rglob("*.webm")) and not list(raw.rglob("*.error.png"))
    assert f"deleted {take}.webm" in r.stdout


@pytest.mark.parametrize("skip", ["texts", "frametext"])
def test_a_console_take_without_one_of_its_text_files_fails(tmp_path, skip):
    r = run_take("00-probe-console", tmp_path, FAKE_SKIP=skip)
    assert r.returncode == 1 and f"no 00-probe-console.{skip}.txt" in r.stdout


def test_a_take_failed_by_its_text_check_says_why_and_keeps_no_text_file(tmp_path):
    r = run_take("00-probe-console", tmp_path, FAKE_TEXT="Account 123456789012")
    raw = tmp_path / "out" / "raw"
    assert r.returncode == 1 and "2: 12-digit number" in r.stdout and "123456789012" not in r.stdout
    assert [f.name for f in raw.iterdir()] == ["00-probe-console.camlog.json"]          # only the masked camlog stays


def test_a_text_file_of_an_earlier_run_does_not_count_for_a_new_one(tmp_path):
    raw = tmp_path / "out" / "raw"; raw.mkdir(parents=True)
    (raw / "00-probe-console.texts.txt").write_text("== 1.0 wide\nTotal traces 18\n")   # no video beside it
    r = run_take("00-probe-console", tmp_path, FAKE_SKIP="texts")
    assert r.returncode == 1 and "no 00-probe-console.texts.txt" in r.stdout
    assert (raw / "old").is_dir() and not (raw / "00-probe-console.texts.txt").exists()


def test_a_take_whose_camlog_cannot_be_read_keeps_no_video_and_no_error_picture(tmp_path):
    r = run_take("01-probe-omni", tmp_path, FAKE_OK="no", FAKE_CAMLOG="truncated")
    raw = tmp_path / "out" / "raw"
    assert r.returncode != 0 and "camlog cannot be read" in r.stdout
    assert not [f for f in raw.iterdir() if f.suffix in (".webm", ".png") or f.name.endswith(".txt")]


def test_a_console_take_with_both_text_files_clean_passes(tmp_path):
    r = run_take("00-probe-console", tmp_path)
    assert r.returncode == 0, r.stdout
    assert (tmp_path / "out" / "raw" / "00-probe-console.webm").exists()


def test_the_text_check_fails_on_the_recording_host_s_name(tmp_path):
    name = subprocess.run(["hostname"], capture_output=True, text=True).stdout.strip()
    if len(name) < 4:
        pytest.skip("the host name is under 4 characters")
    r = run_check(tmp_path, f"ok line\nprompt on {name.upper()} $\n")
    assert r.returncode == 1 and "2: host name" in r.stdout and name.lower() not in r.stdout.lower()


def test_the_text_check_notes_the_home_folder_path_without_failing(tmp_path):
    home = tmp_path / "somebody-home"; home.mkdir()
    f = tmp_path / "t.txt"; f.write_text(f"cd {home}\nTotal traces 18\n")
    r = subprocess.run(["bash", str(REPO / "demo_video/scenes/lib/check_texts.sh"), str(f)],
                       env=isolated(tmp_path, HOME=str(home)), capture_output=True, text=True)
    assert r.returncode == 0, r.stdout
    assert "note: 1 line(s) show the home folder path" in r.stdout and str(home) not in r.stdout
    assert r.stdout.splitlines()[-1].startswith("texts: no account number")


def shell_take(tmp_path, **extra):
    """record.sh on a copy of the scripts with a 'shell' take (the repo has none yet), a stand-in curl that lets the
    shell answer and the stand-in recorder; all under tmp_path."""
    import shutil
    scenes = tmp_path / "copy" / "demo_video" / "scenes"
    shutil.copytree(SCENES / "lib", scenes / "lib")
    shutil.copy(SCENES / "record.sh", scenes / "record.sh")
    (scenes / "10-shell-take").mkdir()
    (scenes / "10-shell-take" / "storyboard.mjs").write_text("export const surfaces = ['shell'];\n")
    bin_ = tmp_path / "bin"; bin_.mkdir()
    (bin_ / "curl").write_text("#!/bin/sh\nexit 0\n"); (bin_ / "curl").chmod(0o755)
    env = private_take(tmp_path, **extra)
    env["PATH"] = f"{bin_}:{env['PATH']}"
    return subprocess.run([str(scenes / "record.sh"), "10-shell-take"], capture_output=True, text=True, env=env, timeout=60)


def test_a_shell_take_failed_by_its_text_check_keeps_no_video_and_no_text_file(tmp_path):
    r = shell_take(tmp_path, FAKE_FRAMETEXT="Account 123456789012")
    raw = tmp_path / "out" / "raw"
    assert r.returncode == 1 and "2: 12-digit number" in r.stdout and "123456789012" not in r.stdout
    assert "a take that failed its text check is not kept" in r.stdout
    assert [f.name for f in raw.iterdir()] == ["10-shell-take.camlog.json"]


def test_a_shell_take_that_fails_for_another_reason_keeps_its_files(tmp_path):
    r = shell_take(tmp_path, FAKE_OK="no")
    raw = tmp_path / "out" / "raw"
    assert r.returncode == 1 and "deleted" not in r.stdout
    assert (raw / "10-shell-take.webm").exists() and (raw / "10-shell-take.error.png").exists()


def test_a_shell_take_without_its_frame_text_fails(tmp_path):
    r = shell_take(tmp_path, FAKE_SKIP="frametext")
    assert r.returncode == 1 and "no 10-shell-take.frametext.txt: a take is not checked without it" in r.stdout


def test_every_test_that_runs_record_sh_or_the_text_check_sets_the_output_folder():
    import ast
    source = Path(__file__).read_text()
    for node in ast.parse(source).body:
        if not isinstance(node, ast.FunctionDef) or node.name in ("isolated", "test_every_test_that_runs_record_sh_or_the_text_check_sets_the_output_folder"):
            continue
        body = ast.get_source_segment(source, node)
        if any(name in body for name in ('"record.sh"', '"check_texts.sh"', "check_texts.sh\"")):
            assert "isolated(" in body or "private_take(" in body, f"{node.name} runs a script that reads or writes demo_video/out without isolated()"


def test_console_login_writes_a_600_file_and_prints_no_token(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(console_login, "role_credentials", lambda role: {"AccessKeyId": "id", "SecretAccessKey": "s",
                        "SessionToken": "t", "Expiration": "2026-12-08T00:00:00Z"})
    monkeypatch.setattr(console_login, "signin_token", lambda creds: "TOKEN-abcdefghij")
    link = console_login.write_link(tmp_path)                 # -> tmp_path / "console-login.txt"
    assert stat.S_IMODE(link.stat().st_mode) == 0o600 and "TOKEN-abcdefghij" in link.read_text()
    assert console_login.main(folder=tmp_path) == 0
    out = capsys.readouterr().out
    assert out.startswith("ok") and "2026-12-08" in out and "TOKEN-abcdefghij" not in out


def test_console_login_says_one_masked_line_when_the_role_cannot_be_assumed(tmp_path, monkeypatch, capsys):
    def refuse(role):
        raise RuntimeError("AccessDenied: arn:aws:iam::123456789012:user/x is not authorized")
    monkeypatch.setattr(console_login, "role_credentials", refuse)
    assert console_login.main(folder=tmp_path) == 1
    out = capsys.readouterr().out
    assert "123456789012" not in out and len(out.splitlines()) == 1 and not (tmp_path / "console-login.txt").exists()


def png_size(path: Path) -> tuple[int, int]:
    """Width and height from a PNG file's header (the IHDR chunk), without an image library."""
    return struct.unpack(">II", path.read_bytes()[16:24])


def test_the_figure_pictures_are_there_and_full_frame():
    names = ["architecture-ko"] + [f"architecture-f{i}-ko" for i in (1, 2, 3)] + [f"chapter-{n}-f2-ko" for n in range(1, 6)]
    for name in names:
        assert png_size(REPO / "demo_video/assets" / f"{name}.png") == (1920, 1080), name


def test_the_figure_says_what_the_script_says():
    svg = (REPO / "demo_video/assets/architecture-ko.svg").read_text()
    for text in ("문서 에이전트", "코드 에이전트", "Amazon Bedrock AgentCore Runtime", "Amazon CloudWatch", "CloudWatch Omni",
                 "GenAI Observability", "Claude Code", "설계 질문 전달", "코드 에이전트 호출", "스팬 전송", "스팬 조회", "수정본 배포"):
        assert text in svg, text
    assert not re.search(r"(?<!\d)\d{12}(?!\d)", svg)


# ---- the operator's terminal (demo_video/tools/operator_pc) ----

OPERATOR = VIDEO / "tools" / "operator_pc"


def test_claude_code_calls_bedrock_in_another_region_denies_the_aws_cli_and_reads_no_aws_folder():
    s = json.loads((REPO / "demo_video/tools/operator_pc/settings.json").read_text())
    assert s["env"]["CLAUDE_CODE_USE_BEDROCK"] == "1" and s["env"]["AWS_REGION"] == "us-east-1"
    allow, deny = s["permissions"]["allow"], s["permissions"]["deny"]
    assert "Bash(aws:*)" in deny and "Bash(uv run pytest:*)" in allow
    assert not {"Bash(uv run:*)", "Bash(git diff:*)", "Bash(git status:*)", "Read", "Glob", "Grep"} & set(allow)
    assert "Bash(git diff)" in allow and any(".aws" in rule for rule in deny)
    assert "dangerously" not in json.dumps(s).lower()


def test_operator_terminal_hides_the_machine():
    src = (REPO / "demo_video/tools/operator_pc/run.sh").read_text()
    assert all(w in src for w in ("env -i", "운영자 $ ", "-i lo", "demo/fix", "uv sync", ".demo-state.json"))
    assert src.count("make_copy") >= 3      # defined once, called by prepare and by fresh


def test_operator_settings_hold_the_rehearsed_tools_and_the_brief_s_values():
    s = json.loads((OPERATOR / "settings.json").read_text())
    assert s["env"] == {"CLAUDE_CODE_USE_BEDROCK": "1", "AWS_REGION": "us-east-1",
                        "ANTHROPIC_MODEL": "us.anthropic.claude-sonnet-5-5", "DISABLE_AUTOUPDATER": "1",
                        "DISABLE_TELEMETRY": "1",
                        # the answers stay in the terminal's scrollback, where a take scrolls back to a table
                        "CLAUDE_CODE_DISABLE_ALTERNATE_SCREEN": "1"}
    assert s["permissions"]["allow"] == [
        "Skill", "mcp__plugin_aws-core_aws-mcp", "Read(~/.claude/plugins/**)", "Edit(./agents/**)", "Edit(./tests/**)",
        "Bash(uv run pytest:*)", "Bash(uv run python scripts/deploy.py:*)", "Bash(uv run python scripts/invoke.py:*)",
        "Bash(git diff)", "Bash(git diff --stat)", "Bash(git status)", "Bash(git status --short)",
        "Bash(uv run python scripts/alert.py:*)"]                 # the rehearsal's prompt 3 stopped without it
    assert s["permissions"]["defaultMode"] == "default"          # asks for what is not allowed; not the automatic mode
    assert set(s["permissions"]["deny"]) == {
        "Bash(aws:*)", "Bash(uv run python scripts/destroy.py:*)", "Read(//**/.aws/**)", "Read(//**/.ssh/**)",
        "Edit(./.demo-state.json)", "Edit(./telemetry_demo/**)", "Edit(./scripts/**)", "Edit(./CLAUDE.md)",
        "Edit(~/.claude/**)"}


def _may_approve(tmp_path, commands: list[str]) -> list[bool]:
    """lib/claude.mjs's mayApprove for each command, through node (a stand-in term.mjs: nothing is started)."""
    plugin = tmp_path / "plugin"; plugin.mkdir(exist_ok=True)
    (plugin / "term.mjs").write_text("export const screenText = async () => '';\n")
    script = ("const { mayApprove } = await import(process.argv[1]);"
              "console.log(JSON.stringify(JSON.parse(process.argv[2]).map(mayApprove)));")
    r = subprocess.run(["node", "--input-type=module", "-e", script, (SCENES / "lib" / "claude.mjs").as_uri(),
                        json.dumps(commands)], capture_output=True, text=True, timeout=30,
                       env={**os.environ, "DEMO_VIDEO_PLUGIN": str(plugin)})
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_may_approve_only_reading_commands_and_the_repo_s_scripts(tmp_path):
    # the three shapes the rehearsal's -p refused, and the scripts the prompts run
    yes = ["cd agents/code_agent; grep -n read_file code_tools.py | head -20; cat agent.py",
           "REQUIRE_FIX=1 uv run pytest tests/test_code_tools.py -q | grep -E 'passed|failed'",
           "grep -n COALESCE scripts/alert.py; uv run python scripts/alert.py status",
           "git ls-files && sed -n 1,40p agents/code_agent/code_tools.py",
           "uv run python scripts/deploy.py --only code_agent", "uv run python scripts/invoke.py --id slow",
           "ls tests || wc -l tests/test_code_tools.py", "diff -u a.py b.py", "git log --oneline -3",
           # a plain assignment names a file for the reading commands after it (seen in a dry run of prompt 1)
           'sed -n 18,100p telemetry_demo/omni.py; F=/x/tool-results/b.txt; grep -n "Span\\|durationNano" $F | head -30',
           # a separator line and a search for the plugin's files (seen in dry runs of prompt 1)
           "sed -n 20,80p $F; echo ----; sed -n 1,60p scripts/measure.py",
           "find ~/.claude/plugins/cache -name sql-logs-traces.md | head -1",
           # stderr dropped or merged: no file written (seen in takes of 50-claude)
           "cd agents/code_agent/sample_repo; ls demo 2>/dev/null; ls ../../../demo; grep -rn -i rtx_timer . | head -60",
           "REQUIRE_FIX=1 uv run pytest -q 2>&1 | tail -5"]
    # the brief's five, and more of the same kind: writing, removing, the AWS CLI, sudo, substitution, destroy
    no = ["cat x > y", "grep a; rm -r b", "uv run python scripts/destroy.py", "aws s3 ls", "echo $(cat f)",
          "cat `ls`", "sudo cat /etc/shadow", "diff <(cat a) b", "cd x && python3 -c 'print(1)'",
          "uv run python scripts/deploy.py; uv run python scripts/destroy.py", "sed -i s/a/b/ f", "git push",
          "grep a f | aws s3 cp - s3://b/k", "uv run pytest -q < input", "catx f", "",
          "F=x python3 run.py", "F=$HOME/x; cat $F; PATH=/tmp", "F=a b",
          "find . -name '*.py' -delete", "find . -exec cat {} +", "find . -fprint list", "echo x > f",
          "cat a 2>/dev/nullx", "cat a 2> /tmp/x", "cat a 2>/tmp/x", "cat a 1>/dev/null", "cat a 2>&1>f"]
    assert _may_approve(tmp_path, yes) == [True] * len(yes)
    assert _may_approve(tmp_path, no) == [False] * len(no)


# A shell dialog as Claude Code 2.1 draws it in the operator's terminal: a command on one row, and one wrapped over
# rows with a border on their left (and a reason under it)
ONE_ROW = [" REQUIRE_FIX=1 uv run pytest tests/test_code_tools.py -q | tail -3"]
WRAPPED = [" │ REQUIRE_FIX=1 uv run pytest tests/test_code_",
           " │ tools.py -q | tail -3", "╌" * 100, "", " │ Compound command contains cd with a relative file read"]


def _dialog(command_rows):
    rows = ["● Running the tests", "", "─" * 100, " Bash command", " Run the tests, show the last lines", "", "╌" * 100,
            *command_rows]
    if rows[-1] is not WRAPPED[-1]: rows.append("╌" * 100)
    return rows + ["", " Do you want to proceed?", " ❯ 1. Yes",
                   "   2. Yes, and don’t ask again for: REQUIRE_FIX=1 uv run pytest tests/test_code_tools.py -q",
                   "   3. No", "", " Esc to cancel · Tab to amend"]


@pytest.mark.parametrize("command_rows", [ONE_ROW, WRAPPED], ids=["one-row", "wrapped"])
def test_a_shell_dialog_s_command_is_the_transcript_s_pending_command_that_it_shows(tmp_path, command_rows):
    DIALOG = _dialog(command_rows)
    plugin = tmp_path / "plugin"; plugin.mkdir()
    (plugin / "term.mjs").write_text("export const screenText = async () => '';\n")
    projects = tmp_path / "projects" / "copy"; projects.mkdir(parents=True)
    asked = "REQUIRE_FIX=1 uv run pytest tests/test_code_tools.py -q | tail -3"
    lines = [{"type": "assistant", "message": {"content": [
                 {"type": "tool_use", "id": "a", "name": "Bash", "input": {"command": "git status"}}]}},
             {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "a", "content": "ok"}]}},
             {"type": "assistant", "message": {"content": [
                 {"type": "tool_use", "id": "b", "name": "Bash", "input": {"command": asked}}]}}]
    (projects / "s.jsonl").write_text("\n".join(json.dumps(l) for l in lines) + "\n")
    script = ("const c = await import(process.argv[1]); const r = JSON.parse(process.argv[2]);"
              "const q = c.question(r); const shown = c.dialogCommand(r, q); const pending = c.pendingCommands(process.argv[3]);"
              "console.log(JSON.stringify({ kind: q.kind, shown, pending, exact: c.askedCommand(shown, pending),"
              "  other: c.askedCommand('git status', pending) }));")
    r = subprocess.run(["node", "--input-type=module", "-e", script, (SCENES / "lib" / "claude.mjs").as_uri(),
                        json.dumps(DIALOG), str(tmp_path / "projects")], capture_output=True, text=True, timeout=30,
                       env={**os.environ, "DEMO_VIDEO_PLUGIN": str(plugin)})
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    assert got["kind"] == "shell" and got["pending"] == [asked]          # git status has its result: not pending
    assert got["exact"] == asked and got["other"] is None


def _fake_repo(tmp_path, with_fix: bool) -> Path:
    """A small git repo with run.sh at its place (and demo/fix when asked), so make_copy runs on something known."""
    repo = tmp_path / "repo"
    (repo / OPERATOR.relative_to(REPO)).mkdir(parents=True)
    for name in ("run.sh", "settings.json"):
        (repo / OPERATOR.relative_to(REPO) / name).write_bytes((OPERATOR / name).read_bytes())
    (repo / OPERATOR.relative_to(REPO) / "run.sh").chmod(0o755)
    (repo / ".gitignore").write_text(".venv/\nbuild/\n.demo-state.json\ndemo_video/out/\n")
    (repo / "README.md").write_text("demo\n")
    (repo / "uv.lock").write_text("lock\n")
    if with_fix:
        (repo / "demo/fix").mkdir(parents=True); (repo / "demo/fix/tools.py").write_text("fixed = True\n")
    git = lambda *a: subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com",
                                     *a], check=True, capture_output=True)
    git("init", "-q", "-b", "main"); git("add", "-A"); git("commit", "-q", "-m", "start")
    return repo


def _fake_bin(tmp_path) -> Path:
    """Stand-ins for uv and claude: uv sync makes .venv; claude records what it sees and answers like the real one
    (an ARN with a 12-digit number in its answer, to see that check masks it)."""
    bin_ = tmp_path / "bin"; bin_.mkdir()
    # uv sync: rewrites a stale uv.lock unless --locked; fails (after making .venv) when the test asks it to
    (bin_ / "uv").write_text('#!/bin/sh\n[ "$1" = sync ] || exit 0\nmkdir -p .venv\n'
                             '[ ! -f "$HOME/../uv-fails" ] || exit 1\n'
                             'case " $* " in *" --locked "*) ;; *) echo rewritten >> uv.lock ;; esac\n')
    (bin_ / "claude").write_text(
        '#!/bin/sh\n'
        'env | cut -d= -f1 | sort > "$HOME/../claude-env.txt"\n'
        'echo "HOME=$HOME PWD=$PWD CONFIG=${CLAUDE_CONFIG_DIR:-none}" >> "$HOME/../claude-seen.txt"\n'
        'case "$1" in\n'
        '  plugin) echo "  > aws-core@claude-plugins-official"; echo "    Version: 1.1.0"; echo "    Status: enabled" ;;\n'
        '  -p) echo "ready, as arn:aws:iam::123456789012:user/x" ;;\n'
        'esac\n')
    for p in bin_.iterdir(): p.chmod(0o755)
    return bin_


def _operator_run(repo, tmp_path, *args, **extra):
    env = isolated(tmp_path, PATH=f"{_fake_bin_path(tmp_path)}:/usr/bin:/bin", **extra)
    return subprocess.run([str(repo / OPERATOR.relative_to(REPO) / "run.sh"), *args], capture_output=True, text=True,
                          env=env, timeout=60)


def _fake_bin_path(tmp_path) -> Path:
    return tmp_path / "bin" if (tmp_path / "bin").exists() else _fake_bin(tmp_path)


def _copy(tmp_path) -> Path:
    return tmp_path / "out" / "operator-pc" / "home" / "agent-telemetry-agentcore-omni-claude-code"


@pytest.mark.parametrize("with_fix", [True, False])
def test_fresh_makes_a_clean_working_copy_without_the_fix_and_keeps_the_state_and_the_site(tmp_path, with_fix):
    repo = _fake_repo(tmp_path, with_fix)
    r = _operator_run(repo, tmp_path, "fresh")
    assert r.returncode == 0, r.stdout + r.stderr
    copy_ = _copy(tmp_path)
    assert (copy_ / "README.md").exists() and (copy_ / ".venv").is_dir() and not (copy_ / "demo").exists()
    git = lambda *a: subprocess.run(["git", "-C", str(copy_), *a], capture_output=True, text=True).stdout
    assert git("status", "--porcelain") == "" and git("remote") == ""
    assert len(git("log", "--oneline").splitlines()) == (2 if with_fix else 1)
    (copy_ / ".demo-state.json").write_text('{"deployed": true}')
    (copy_ / "build/site").mkdir(parents=True); (copy_ / "build/site/index.html").write_text("site")
    (copy_ / "README.md").write_text("changed by Claude Code\n")
    r = _operator_run(repo, tmp_path, "fresh")
    assert r.returncode == 0, r.stdout + r.stderr
    assert (copy_ / ".demo-state.json").read_text() == '{"deployed": true}'
    assert (copy_ / "build/site/index.html").read_text() == "site"
    assert (copy_ / "README.md").read_text() == "demo\n" and git("status", "--porcelain") == ""
    assert (repo / "demo/fix").exists() == with_fix                     # the repo itself is untouched


def test_check_runs_claude_in_the_operator_s_own_home_and_masks_account_numbers(tmp_path):
    repo = _fake_repo(tmp_path, with_fix=False)
    assert _operator_run(repo, tmp_path, "fresh").returncode == 0
    r = _operator_run(repo, tmp_path, "check", CLAUDE_CONFIG_DIR=str(tmp_path / "not-this"))
    assert r.returncode == 0, r.stdout + r.stderr
    lines = r.stdout.strip().splitlines()
    assert len(lines) == 3 and lines[0].startswith("ok:") and lines[1].startswith("ok:"), lines
    assert lines[2] == "skipped: nothing deployed"
    assert not re.search(r"\d{12}", r.stdout + r.stderr)
    home = tmp_path / "out" / "operator-pc" / "home"
    seen = (home.parent / "claude-seen.txt").read_text()
    assert f"HOME={home} " in seen and "CONFIG=none" in seen and f"PWD={_copy(tmp_path)}" in seen
    names = set((home.parent / "claude-env.txt").read_text().split())
    assert "CLAUDE_CONFIG_DIR" not in names and "USER" not in names and "HOSTNAME" not in names


def test_check_fails_when_a_state_file_exists_but_the_prompts_do_not(tmp_path):
    repo = _fake_repo(tmp_path, with_fix=False)
    assert _operator_run(repo, tmp_path, "fresh").returncode == 0
    (_copy(tmp_path) / ".demo-state.json").write_text("{}")
    r = _operator_run(repo, tmp_path, "check")
    assert r.returncode == 1 and "prompts/" in r.stdout.strip().splitlines()[-1], r.stdout


def test_operator_run_sh_refuses_bad_usage_and_forget_deletes_only_its_folder(tmp_path):
    repo = _fake_repo(tmp_path, with_fix=False)
    for args in ((), ("nope",), ("term", "extra")):
        assert _operator_run(repo, tmp_path, *args).returncode == 2, args
    (tmp_path / "out" / "operator-pc" / "home").mkdir(parents=True)
    r = _operator_run(repo, tmp_path, "forget")
    assert r.returncode == 0 and not (tmp_path / "out" / "operator-pc").exists()
    assert (tmp_path / "out" / "session").is_dir()


def test_prepare_answers_claude_s_first_start_questions_in_the_operator_s_own_claude_json(tmp_path):
    repo = _fake_repo(tmp_path, with_fix=False)
    home = tmp_path / "out" / "operator-pc" / "home"
    home.mkdir(parents=True)
    copy_ = str(_copy(tmp_path))
    (home / ".claude.json").write_text(json.dumps({"userID": "kept", "projects": {copy_: {"allowedTools": []}}}))
    r = _operator_run(repo, tmp_path, "prepare")
    assert r.returncode == 0, r.stdout + r.stderr
    c = json.loads((home / ".claude.json").read_text())
    assert c["hasCompletedOnboarding"] is True and c["hasSeenAutoDefaultNudge"] is True and c["userID"] == "kept"
    assert list(c["projects"]) == [copy_]                       # the working copy only, no parent folder
    assert c["projects"][copy_] == {"allowedTools": [], "hasTrustDialogAccepted": True}
    before = (home / ".claude.json").read_text()
    r = _operator_run(repo, tmp_path, "prepare")
    assert r.returncode == 0 and "kept: ~/.claude.json" in r.stdout, r.stdout + r.stderr
    assert (home / ".claude.json").read_text() == before
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == ["operator-pc", "session"]


def test_no_aws_key_variable_reaches_the_operator_s_environment(tmp_path):
    repo = _fake_repo(tmp_path, with_fix=False)
    value = "not-a-real-secret-but-a-test-value"
    for sub in ("prepare", "fresh", "check", "term"):
        r = _operator_run(repo, tmp_path, sub, AWS_SECRET_ACCESS_KEY=value, AWS_SESSION_TOKEN=value)
        assert r.returncode == 1, (sub, r.stdout + r.stderr)
        assert "AWS_SECRET_ACCESS_KEY" in r.stdout and "AWS_SESSION_TOKEN" in r.stdout and "AWS files" in r.stdout, sub
        assert value not in r.stdout + r.stderr
    assert not (tmp_path / "out" / "operator-pc" / "claude-seen.txt").exists()
    assert not (tmp_path / "out" / "operator-pc" / "home").exists()


def test_a_relative_output_folder_still_gives_an_absolute_home_and_trust_entry(tmp_path):
    repo = _fake_repo(tmp_path, with_fix=False)
    env = isolated(tmp_path, PATH=f"{_fake_bin_path(tmp_path)}:/usr/bin:/bin", DEMO_VIDEO_OUT="out")
    r = subprocess.run([str(repo / OPERATOR.relative_to(REPO) / "run.sh"), "prepare"], capture_output=True, text=True,
                       env=env, cwd=tmp_path, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    home = (tmp_path / "out" / "operator-pc" / "home").resolve()
    copy_ = home / "agent-telemetry-agentcore-omni-claude-code"
    assert list(json.loads((home / ".claude.json").read_text())["projects"]) == [str(copy_)]
    assert f"HOME={home} " in (home.parent / "claude-seen.txt").read_text()


def _carry_with_state(tmp_path) -> Path:
    carry = tmp_path / "out" / "operator-pc" / "carry.Ab12Cd"
    carry.mkdir(parents=True); (carry / ".demo-state.json").write_text('{"deployed": true}')
    return carry


def test_a_state_file_left_aside_by_a_failed_fresh_is_never_lost_or_overlooked(tmp_path):
    repo = _fake_repo(tmp_path, with_fix=False)
    assert _operator_run(repo, tmp_path, "fresh").returncode == 0
    carry = _carry_with_state(tmp_path)
    r = _operator_run(repo, tmp_path, "forget")
    assert r.returncode == 1 and (carry / ".demo-state.json").exists(), r.stdout
    r = _operator_run(repo, tmp_path, "fresh")
    assert r.returncode == 1 and "carry.Ab12Cd" in r.stdout and (carry / ".demo-state.json").exists(), r.stdout
    r = _operator_run(repo, tmp_path, "check")
    last = r.stdout.strip().splitlines()[-1]
    assert r.returncode == 1 and last.startswith("failed:") and "carry.Ab12Cd" in last, r.stdout


def test_prepare_never_rebuilds_a_copy_that_holds_a_state_file(tmp_path):
    repo = _fake_repo(tmp_path, with_fix=False)
    assert _operator_run(repo, tmp_path, "fresh").returncode == 0
    copy_ = _copy(tmp_path)
    (copy_ / ".demo-state.json").write_text('{"deployed": true}')
    subprocess.run(["rm", "-rf", str(copy_ / ".venv"), str(tmp_path / "out" / "operator-pc" / "copy-made")], check=True)
    r = _operator_run(repo, tmp_path, "prepare")
    assert r.returncode == 1 and "fresh" in r.stdout, r.stdout + r.stderr
    assert (copy_ / ".demo-state.json").read_text() == '{"deployed": true}'


def test_uv_sync_keeps_the_lock_and_a_copy_that_failed_is_made_again(tmp_path):
    repo = _fake_repo(tmp_path, with_fix=False)
    r = _operator_run(repo, tmp_path, "fresh")
    assert r.returncode == 0, r.stdout + r.stderr                   # uv sync --locked: uv.lock not rewritten
    fails = tmp_path / "out" / "operator-pc" / "uv-fails"
    fails.write_text("")
    assert _operator_run(repo, tmp_path, "fresh").returncode != 0
    fails.unlink()
    r = _operator_run(repo, tmp_path, "prepare")
    assert r.returncode == 0 and "made: the working copy" in r.stdout, r.stdout + r.stderr
    r = _operator_run(repo, tmp_path, "prepare")
    assert "kept: the working copy" in r.stdout, r.stdout


def test_stop_and_forget_kill_only_their_own_ttyd(tmp_path):
    repo = _fake_repo(tmp_path, with_fix=False)
    for sub in ("stop", "forget"):
        other = subprocess.Popen(["sleep", "60"])
        try:
            (tmp_path / "out" / "operator-pc").mkdir(parents=True, exist_ok=True)
            (tmp_path / "out" / "operator-pc" / "ttyd.pid").write_text(f"{other.pid}\n")
            r = _operator_run(repo, tmp_path, sub)
            assert r.returncode == 0, r.stdout + r.stderr
            assert other.poll() is None, f"{sub} killed a process that is not its ttyd"
            assert not (tmp_path / "out" / "operator-pc" / "ttyd.pid").exists()
        finally:
            other.kill(); other.wait()


def test_prepare_replaces_an_older_permission_list_in_the_operator_s_settings(tmp_path):
    repo = _fake_repo(tmp_path, with_fix=False)
    claude_dir = tmp_path / "out" / "operator-pc" / "home" / ".claude"
    claude_dir.mkdir(parents=True)
    (claude_dir / "settings.json").write_text(json.dumps(
        {"permissions": {"allow": ["Bash(git diff:*)", "Read"]}, "enabledPlugins": {"aws-core@claude-plugins-official": True}}))
    r = _operator_run(repo, tmp_path, "prepare")
    assert r.returncode == 0, r.stdout + r.stderr
    merged = json.loads((claude_dir / "settings.json").read_text())
    assert merged["permissions"] == json.loads((OPERATOR / "settings.json").read_text())["permissions"]
    assert merged["enabledPlugins"] == {"aws-core@claude-plugins-official": True}       # the plugin install's key kept


# ------------------------------------------------------------------------------------- the state a take needs

TAKE_STATE = SCENES / "lib" / "take_state.py"


def _load_take_state():
    """demo_video/scenes/lib/take_state.py as a module; None while it does not exist (its tests then fail)."""
    if not TAKE_STATE.exists():
        return None
    spec = importlib.util.spec_from_file_location("demo_video_take_state", TAKE_STATE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


take_state = _load_take_state()


def test_a_take_on_stale_state_is_refused():
    state = {"deployed": True, "code_state": "modified", "code_version": 2, "alert": True, "slow_sessions": [
        {"session": "s2", "trace_id": "t2", "trace_seconds": 14.0, "tool_calls": 2, "minutes_ago": 5.0},
        {"session": "s1", "trace_id": "t1", "trace_seconds": 48.0, "tool_calls": 22, "minutes_ago": 70.0}]}
    assert take_state.differences(state, {"deployed": True, "code_state": "modified", "slow_after_within": 45}) == []
    lines = take_state.differences(state, {"code_state": "before", "alert": False, "slow_before_within": 45})
    assert len(lines) == 3 and lines[0] == "code_state: want before, is modified"
    assert take_state.differences(state, {"min_code_version": 3}) == ["code_version: want 3 or more, is 2"]


def test_a_take_with_no_slow_run_or_nothing_deployed_is_refused_and_an_unknown_want_is_an_error():
    state = {"deployed": False, "code_state": "before", "code_version": None, "alert": False, "slow_sessions": []}
    assert take_state.differences(state, {"deployed": False, "code_state": "before"}) == []
    assert take_state.differences(state, {"deployed": True}) == ["deployed: want true, is false"]
    assert take_state.differences(state, {"min_code_version": 1}) == ["code_version: want 1 or more, is none"]
    [line] = take_state.differences(state, {"slow_before_within": 45})
    assert line.startswith("slow_before_within: want ") and "none" in line
    with pytest.raises(ValueError):
        take_state.differences(state, {"deploy": True})


def _working_copy(tmp_path, *, modified=False, state=None) -> Path:
    """A stand-in for the operator's working copy: the code agent's tools, the before copy and a state file."""
    work = tmp_path / "work"
    (work / "agents" / "code_agent").mkdir(parents=True)
    (work / "demo" / "before").mkdir(parents=True)
    (work / "demo" / "before" / "code_tools.py").write_text("def read_file(): ...\n")
    (work / "agents" / "code_agent" / "code_tools.py").write_text("def read_files(): ...\n" if modified else "def read_file(): ...\n")
    if state is not None:
        (work / ".demo-state.json").write_text(json.dumps(state))
    return work


def test_read_state_reads_the_working_copy_and_omni_through_its_query(tmp_path):
    from datetime import datetime, timezone
    work = _working_copy(tmp_path, modified=True, state={"runtimes": {
        "code_agent": {"id": "c", "arn": "arn:aws:bedrock-agentcore:us-west-2:123456789012:runtime/c", "version": "3"},
        "doc_agent": {"id": "d", "arn": "arn:aws:bedrock-agentcore:us-west-2:123456789012:runtime/d", "version": "1"}},
        "alert": {"id": "a", "space_id": "s"}})
    asked = []
    rows = [{"traceId": "t2", "session": "agenttelemetry-slow-2", "started": "2026-12-07T17:26:01.222", "seconds": "14.8", "tool_calls": "4", "code_spans": "1"},
            {"traceId": "t1", "session": "agenttelemetry-slow-1", "started": "2026-12-07T17:16:29.015", "seconds": "47.9", "tool_calls": "39", "code_spans": "1"}]
    now = datetime(2026, 12, 7, 17, 36, 29, 15000, tzinfo=timezone.utc)
    state = take_state.read_state(work, query=lambda sql: asked.append(sql) or rows, now=now)
    assert state["deployed"] is True and state["code_state"] == "modified" and state["code_version"] == 3 and state["alert"] is True
    assert [s["session"] for s in state["slow_sessions"]] == ["agenttelemetry-slow-2", "agenttelemetry-slow-1"]
    assert state["slow_sessions"][1] == {"session": "agenttelemetry-slow-1", "trace_id": "t1", "trace_seconds": 47.9,
                                         "tool_calls": 39, "minutes_ago": 20.0, "kind": "before"}
    assert "agenttelemetry-slow-%" in asked[0] and "3 HOUR" in asked[0]
    assert "123456789012" not in json.dumps(state)


def test_read_state_of_a_copy_with_nothing_deployed(tmp_path):
    state = take_state.read_state(_working_copy(tmp_path), query=lambda sql: [])
    assert state == {"deployed": False, "code_state": "before", "code_version": None, "alert": False, "slow_sessions": []}


def test_every_console_and_omni_take_opens_privately():
    takes = sorted(SCENES.glob("*/storyboard.mjs"))
    assert any(p.parent.name == "20-console" for p in takes)
    for path in takes:
        source = path.read_text()
        surfaces = re.search(r"^export const surfaces = \[([^\]]*)\];$", source, re.M)
        assert surfaces, f"{path.parent.name} names no surface"
        if re.search(r"'(console|omni)'", surfaces.group(1)):
            assert "openPrivately(" in source, f"{path.parent.name} films the console or Omni without openPrivately"


def _slow(session, tool_calls, minutes_ago, kind):
    return {"session": session, "trace_id": f"t-{session}", "trace_seconds": 40.0, "tool_calls": tool_calls,
            "minutes_ago": minutes_ago, "kind": kind}


def test_a_slow_trace_without_the_code_agent_s_spans_counts_for_neither_window():
    state = {"deployed": True, "code_state": "before", "code_version": 1, "alert": False,
             "slow_sessions": [_slow("fresh", 2, 5.0, "partial"), _slow("old", 39, 70.0, "before")]}
    assert len(take_state.differences(state, {"slow_before_within": 45})) == 1    # the fresh one is not a before run yet
    assert len(take_state.differences(state, {"slow_after_within": 45})) == 1     # nor an after run
    only_before = {**state, "slow_sessions": [_slow("b", 39, 5.0, "before")]}
    assert take_state.differences(only_before, {"slow_before_within": 45}) == []
    assert len(take_state.differences(only_before, {"slow_after_within": 45})) == 1


def test_read_state_tells_before_after_and_partial_apart_and_skips_a_trace_without_its_root(tmp_path):
    row = lambda t, calls, code, seconds="40.0": {"traceId": t, "session": f"agenttelemetry-slow-{t}", "started": "2026-12-07T17:00:00",
                                                  "seconds": seconds, "tool_calls": str(calls), "code_spans": str(code)}
    rows = [row("b", 39, 1), row("a", 4, 1), row("p", 2, 0), row("m", 12, 1), row("noroot", 39, 1, seconds=None)]
    state = take_state.read_state(_working_copy(tmp_path), query=lambda sql: rows)
    assert {s["trace_id"]: s["kind"] for s in state["slow_sessions"]} == {"b": "before", "a": "after", "p": "partial", "m": "partial"}


def _cli(monkeypatch, tmp_path, capsys, argv, query=lambda sql: []):
    monkeypatch.setenv("DEMO_WORKDIR", str(_working_copy(tmp_path)))
    code = take_state.main(argv, query=query)
    return code, capsys.readouterr().out


def test_take_state_s_command_line_exits_0_1_or_2(monkeypatch, tmp_path, capsys):
    code, out = _cli(monkeypatch, tmp_path, capsys, [])
    assert code == 0 and json.loads(out)["deployed"] is False
    assert _cli(monkeypatch, tmp_path / "1", capsys, ["--need", '{"deployed": false}']) == (0, "")
    code, out = _cli(monkeypatch, tmp_path / "2", capsys, ["--need", '{"deployed": true}'])
    assert (code, out) == (1, "deployed: want true, is false\n")
    for i, bad in enumerate(('{"deployed": tru', '{"deploy": true}', '[1]')):
        code, out = _cli(monkeypatch, tmp_path / f"bad{i}", capsys, ["--need", bad])
        assert code == 2 and len(out.strip().splitlines()) == 1, (bad, out)


def test_a_failed_omni_query_prints_its_kind_only(monkeypatch, tmp_path, capsys):
    def fails(sql):
        raise RuntimeError("AccessDenied for arn:aws:iam::123456789012:user/someone")
    code, out = _cli(monkeypatch, tmp_path, capsys, [], query=fails)
    assert code == 2 and out.strip() == "take_state: the state could not be read: RuntimeError"


def test_may_write_only_the_files_the_settings_let_claude_code_edit(tmp_path):
    """A file question ("Do you want to overwrite code_tools.py?") is answered Yes only for a file under the working
    copy's agents/ or tests/ (settings.json's Edit allows), never elsewhere or through '..'."""
    plugin = tmp_path / "plugin"; plugin.mkdir()
    (plugin / "term.mjs").write_text("export const screenText = async () => '';\n")
    copy = "/x/operator-pc/home/agent-telemetry-agentcore-omni-claude-code"
    paths = [f"{copy}/agents/code_agent/code_tools.py", f"{copy}/tests/test_code_tools.py",
             f"{copy}/scripts/deploy.py", f"{copy}/telemetry_demo/omni.py", f"{copy}/agents/../scripts/x.py",
             f"{copy}/.demo-state.json", "/x/operator-pc/home/.claude/settings.json", f"{copy}/agents", "agents/a.py"]
    script = ("const c = await import(process.argv[1]); const [copy, paths] = JSON.parse(process.argv[2]);"
              "console.log(JSON.stringify(paths.map(p => c.mayWrite(p, copy))));")
    r = subprocess.run(["node", "--input-type=module", "-e", script, (SCENES / "lib" / "claude.mjs").as_uri(),
                        json.dumps([copy, paths])], capture_output=True, text=True, timeout=30,
                       env={**os.environ, "DEMO_VIDEO_PLUGIN": str(plugin)})
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == [True, True, False, False, False, False, False, False, False]
    # the question names the file only: the one pending Write or Edit of that name is the file
    pending = [{"name": "Write", "input": {"file_path": paths[0]}}, {"name": "Bash", "input": {"command": "ls"}}]
    script = ("const c = await import(process.argv[1]); const p = JSON.parse(process.argv[2]);"
              "console.log(JSON.stringify([c.askedFile('Do you want to overwrite code_tools.py?', p),"
              " c.askedFile('Do you want to overwrite other.py?', p), c.askedFile('Do you want to proceed?', p)]));")
    r = subprocess.run(["node", "--input-type=module", "-e", script, (SCENES / "lib" / "claude.mjs").as_uri(),
                        json.dumps(pending)], capture_output=True, text=True, timeout=30,
                       env={**os.environ, "DEMO_VIDEO_PLUGIN": str(plugin)})
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == [paths[0], None, None]
