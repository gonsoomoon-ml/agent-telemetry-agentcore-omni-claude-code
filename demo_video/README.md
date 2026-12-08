# 데모 영상을 만든 방법

이 폴더는 약 6분짜리 데모 영상(1920×1080, 한국어 자막, 한국어 내레이션)을 만드는 스크립트와 그 재료를 담습니다.
영상은 두 에이전트를 Amazon Bedrock AgentCore Runtime에 올리고, 콘솔과 CloudWatch Omni에서 느리고 토큰을 많이 쓰는 질문을 찾고, Claude Code가 원인을 찾아 고친 뒤 숫자가 줄어드는 것을 보여 줍니다.

에이전트를 배포하고 테스트하는 데에는 이 폴더가 필요 없습니다. `demo_video/`를 뺀 리포의 나머지(`agents/`, `telemetry_demo/`, `scripts/`, `tests/`)만으로 충분합니다.

## 어떻게 만들었는지

- 화면은 모두 실제 시스템입니다. 테이크 8개(`10-run`, `20-console`, `30-omni-find`, `40-omni-trace`, `50-claude`, `70-rerun`, `71-omni-compare`, `72-claude-alert`)를 2026-12-07에 찍었습니다.
- 테이크 하나는 `demo_video/scenes/record.sh <테이크>`가 그 폴더의 `storyboard.mjs`대로 찍고, 찍은 뒤 화면의 글에 계정 번호, 이메일, 키, 가릴 낱말이 없는지 검사합니다.
- Claude Code 장면은 처음 몇 번 찍은 것을 쓰지 않았습니다. 권한을 묻는 질문의 모양이 실행할 때마다 달라져 테이크가 중간에 멈췄기 때문입니다.
- 그래서 운영자의 Claude Code는 허용 목록 밖의 호출을 묻지 않고 거절하는 모드(`dontAsk`)로 실행했습니다. 그 결과 거절된 명령 하나가 화면에 빨간 줄로 남았고, 내레이션이 그 사실을 말합니다. 허용 목록 안의 호출은 묻지 않고 실행합니다(아래 "운영자의 Claude Code가 묻지 않고 하는 일").
- 자막, 내레이션, 카드, 강조 상자, 조각의 창은 모두 `demo_video/scripts/build.py` 한 파일에 있습니다. 글을 고칠 때는 이 파일을 고치고 다시 빌드합니다. 빌드는 카드 그림을 매번 새로 그리고, 바뀐 내레이션만 다시 합성합니다.
- 장 그림의 kicker와 제목은 그림 파일(`demo_video/assets/chapter-<n>-f2-ko.png`)에 그려져 있습니다. `build.py`의 `FIGURES`에서 이 글을 고치면 아래 "그림을 다시 그리는 명령"으로 그림도 다시 만듭니다.
- 빌드 한 줄은 다음과 같습니다.

```bash
# demo-video 플러그인의 scripts 폴더와 Polly를 부를 리전을 먼저 내보냅니다
export DEMO_VIDEO_PLUGIN=<demo-video 플러그인의 scripts 폴더>
export AWS_REGION=us-west-2
python3 demo_video/scripts/build.py --voice    # 클립, 카드, 음성, 릴, 검사, 확인 페이지, 자막 파일을 만듭니다
```

- 빌드는 자막 상자를 불투명하게, 빨간 강조 상자의 테두리를 4픽셀로 그리게 합니다(`build.py`의 `LOOK`). 자막 뒤로 화면의 글자가 비치지 않고, 터미널의 한 줄을 둘러싼 상자가 위아래 줄을 가로지르지 않게 하려는 것입니다. 환경 변수 `DEMO_BEAT_BOX`, `DEMO_HIGHLIGHT_THICK`을 먼저 내보내면 그 값을 씁니다.
- 결과는 git에 올리지 않는 `demo_video/out/`에 생깁니다. 영상은 `out/reels/agent-telemetry-main-ko-voice.mp4`, 자막 파일은 같은 이름의 `.srt`, 검사 결과와 확인 페이지는 `out/reports/main-ko-voice/`입니다.
- 자막 파일은 빌드의 마지막 단계에서 플러그인의 `edit_demo.py subtitles`가 릴의 계획 파일(`.voice.json`)과 내레이션 글(`out/voice/ko/lines.json`)로 만듭니다. 내레이션 한 문장이 자막 하나입니다.
- `demo_video/poster.png`는 `40-omni-trace`의 Timeline 화면에 제목을 얹은 한 장입니다.

### 그림을 다시 그리는 명령

그림은 cloud-diagram 플러그인 2.5.0의 그림 생성기(`aws-diagram` skill의 `scripts/pygen`)가 `demo_video/diagram/spec_architecture.py`를 읽어 그립니다. 이 스펙은 2.5.0 생성기의 내부 함수를 쓰므로, 다른 버전에서는 그림이 달라지거나 멈출 수 있습니다.

```bash
# cloud-diagram 플러그인 2.5.0의 aws-diagram skill에 있는 scripts/pygen 폴더를 먼저 내보냅니다
export CLOUD_DIAGRAM_PYGEN=<cloud-diagram 플러그인의 scripts/pygen 폴더>
python3 $CLOUD_DIAGRAM_PYGEN/build.py demo_video/diagram --out demo_video/out/diagram --langs ko,en --strict --png --frames
cd demo_video/out/diagram    # 영상과 두 README가 쓰는 그림만 assets/로 옮깁니다
cp architecture-ko.svg architecture-ko.png architecture-f1-ko.png architecture-f2-ko.png architecture-f3-ko.png \
   chapter-1-f2-ko.png chapter-2-f2-ko.png chapter-3-f2-ko.png chapter-4-f2-ko.png chapter-5-f2-ko.png \
   architecture-en.svg architecture-en.png ../../assets/
```

## 다시 만들려면 필요한 도구

| 도구 | 쓰임 |
|---|---|
| demo-video 플러그인 ([claude-extensions](https://github.com/gonsoomoon-ml/claude-extensions/tree/main/plugins/demo-video), 1.8.0 이상) | 테이크를 찍는 `record_demo.mjs`, 조각을 자르고 자막과 상자를 입히는 `edit_demo.py clip`, 카드를 그리는 `make_cards.py`, 음성과 릴과 자막 파일을 만드는 `edit_demo.py`, 소리와 상자를 검사하는 `check_demo.py`를 씁니다. |
| cloud-diagram 플러그인 2.5.0 | 구성 그림과 장 그림을 그립니다(위의 명령, `$CLOUD_DIAGRAM_PYGEN`). |
| Python과 Pillow | `build.py`를 실행하는 Python으로 플러그인의 스크립트도 실행합니다. `make_cards.py`는 Pillow가 필요하고, Pillow는 이 리포의 `pyproject.toml`에 없으므로 따로 설치합니다. |
| ffmpeg | 조각을 자르고, 속도를 바꾸고, 자막과 상자를 입히고, 릴을 이어 붙입니다. 함께 설치되는 ffprobe가 테이크의 길이를 잽니다. |
| AWS CLI와 Amazon Polly | 플러그인의 음성 단계가 AWS CLI로 Polly를 불러 내레이션을 읽습니다(`Seoyeon`, `generative`, `ko-KR`). 빌드에서 AWS를 부르는 것은 이것뿐입니다. |
| Node.js와 Playwright | 테이크를 찍는 `record.sh`, 장면의 스크립트, `omni_session.mjs`를 실행합니다. Playwright는 `PLAYWRIGHT_ROOT`가 가리키는 폴더에 둡니다. |
| jq, perl, curl | `record.sh`가 기록(camlog)을 읽고, 출력과 기록에서 비공개 값을 가리고, 운영자의 터미널이 응답하는지 확인합니다. `run.sh`도 jq와 perl을 씁니다. |
| ttyd | 운영자의 터미널을 브라우저 화면으로 보여 줍니다(`demo_video/tools/operator_pc/run.sh term`). |
| uv와 Claude Code CLI | `run.sh`가 운영자의 작업 사본을 만들고(`uv sync`), 그 안에서 Claude Code CLI를 Amazon Bedrock으로 실행합니다. |
| `aws-core` 플러그인 | 운영자의 Claude Code가 이 플러그인의 Omni skills와 도구로 Omni에 쿼리를 보냅니다. |
| 읽기 전용 역할 | `console_login.py`가 IAM 역할 `DEMO_RECORDER_ROLE`(기본값 `omni-demo-recorder`)을 한 시간 동안 맡아 콘솔 로그인 링크를 만들고, `omni_session.mjs`가 그 세션으로 Omni에 로그인합니다. 이 역할은 이 서버의 IAM 사용자가 맡을 수 있어야 하고, 콘솔의 CloudWatch 화면을 읽을 권한과 Omni 스페이스에 들어갈 그랜트가 있어야 합니다. 쓰기 권한은 필요 없습니다. |

리포의 테스트(`uv run pytest -q`)는 이 도구들이 없어도 실패하지 않습니다. Node.js(14.8 이상), jq, perl이 필요한 영상 테스트는 그 도구가 없으면 이유를 출력하고 건너뜁니다.

찍은 테이크(`out/raw/`)는 리포에 없습니다. `out/`은 git에 올리지 않기 때문입니다. 그래서 이 리포만으로는 영상을 다시 빌드할 수 없고, 테이크를 새로 찍어야 합니다. 테이크를 다시 찍으려면 에이전트가 배포되어 있어야 하고, 영상을 만든 계정에서는 모두 지웠습니다. 테이크가 있는 곳에서 글만 고칠 때는 그 테이크로 다시 빌드합니다. 새 테이크로 빌드할 때는 `build.py`의 조각의 창과 자막의 기준점(`tap#N`처럼 몇 번째 누름인지로 정한 것 포함)을 그 테이크의 기록과 맞춰 봐야 합니다.

## 운영자의 Claude Code가 묻지 않고 하는 일

화면 속 Claude Code는 이 서버의 사용자로, 따로 만든 HOME(`out/operator-pc/home`)에서 실행했습니다. 읽기 전용 역할은 콘솔과 Omni를 찍는 세션에만 썼고, 운영자의 터미널은 데모를 배포하는 자격 증명을 썼습니다. 그래서 `demo_video/tools/operator_pc/settings.json`의 허용 목록으로 Claude Code는 묻지 않고 다음을 할 수 있습니다.

- `mcp__plugin_aws-core_aws-mcp`: `aws-core` 플러그인의 도구 전부입니다. 터미널의 자격 증명이 허락하는 AWS 호출은 무엇이든 할 수 있습니다.
- `Edit(./agents/**)`, `Edit(./tests/**)`와 `Bash(uv run pytest:*)`: 코드와 테스트를 고치고, 스스로 쓴 코드를 테스트로 실행할 수 있습니다.
- `scripts/deploy.py`, `scripts/invoke.py`, `scripts/alert.py`: AWS에 리소스를 만들고 바꾸며, 비용이 듭니다.
- 허용 목록에 없어도 Claude Code가 묻지 않고 쓰는 읽기 도구가 있습니다. 거부 목록이 막는 읽기는 `.aws`와 `.ssh` 폴더뿐이므로, 작업 사본 밖의 파일이 읽히지 않는다고 기대하지 않습니다.

거부 목록은 `aws` 명령, `scripts/destroy.py`, 그리고 상태 파일, `telemetry_demo/`, `scripts/`, `CLAUDE.md`, `~/.claude`의 수정을 막습니다. 수정을 허용하는 규칙 중 두 개는 `~/agent-telemetry-agentcore-omni-claude-code` 아래를 가리킵니다. `run.sh`는 작업 사본을 운영자 HOME 아래에 이 이름으로 만들므로 규칙이 맞지만, 이 설정을 다른 곳에서 쓰면 그 리포 폴더의 경로로 바꿔야 합니다.

ttyd에는 비밀번호가 없습니다. 이 서버 안에서만 접속할 수 있게 하고(`-i lo`), ttyd가 보낸 페이지만 터미널을 열 수 있게 했을 뿐입니다(`-O`).

따라 할 때는 권한을 좁힌 IAM 역할이나 컨테이너에서 실행하기를 권합니다. 가릴 낱말 파일 `out/session/private-words.txt`는 권한 600으로 둡니다(`record.sh`는 다른 권한이면 콘솔과 Omni를 찍지 않습니다).

## 가린 것

- 영상에 쓴 테이크는 화면의 글에 계정 번호, 사람 이름, 이메일, 호스트 이름이 없는지 검사했습니다.
- 녹화할 때 콘솔의 위쪽 막대(사람 이름과 역할 이름이 나오는 곳)와 Omni의 스페이스 이름을 가렸습니다.
- 콘솔에서는 위쪽 막대 안에 뜨는 콘솔 안내(tour)를 닫았고, Model Invocations 화면 아래의 호출 목록을 가렸습니다. 그 목록의 요청 ID에는 계정 번호처럼 보이는 12자리 숫자가 나올 수 있습니다.
- Omni에서는 사이드바를 접고, 접힌 사이드바의 스페이스 선택기를 가렸습니다.
- 가릴 낱말은 git에 올리지 않는 `out/session/private-words.txt`(권한 600)에 두었고, `record.sh`는 화면의 글에서 그 낱말을 찾으면 테이크를 남기지 않습니다. 콘솔이나 Omni 테이크가 실패하거나 중간에 멈추면 영상을 남기지 않습니다.
- 녹화가 끝나면 `out/session/`을 직접 지웁니다. 이 폴더를 지우는 도구는 없습니다.
- 운영자의 터미널은 환경 변수와 프롬프트에 이 서버의 사용자 이름과 호스트 이름이 없게 실행했습니다. 다만 운영자의 HOME은 실제 홈 폴더 아래에 있으므로, 프로그램이 전체 경로를 출력하면 그 이름이 보일 수 있습니다. 텍스트 검사는 그런 줄을 알려 줄 뿐 실패로 보지 않습니다. 영상에 쓴 테이크의 화면 글에는 그런 줄이 없습니다.

## 속도와 잘라 낸 기다림

- 누르고 치는 구간은 1.25배로 보여 줍니다.
- 기다림(배포, 질문의 실행, Claude Code가 일하는 동안)은 따로 잘라 4배로 붙였습니다.
- 첫 배포에서 두 Runtime이 READY가 되기까지의 긴 기다림과, Claude Code가 코드 에이전트를 다시 배포하는 동안의 긴 기다림은 가운데를 잘라 냈습니다.

## 화면의 숫자

- 화면들은 같은 느린 질문의 서로 다른 실행을 보여 주므로, 숫자가 화면마다 조금씩 다릅니다.
- 고치기 전은 터미널에서 49.3초, 트레이스에서 47.09초, Compare에서 57.74초입니다. 고친 뒤 다시 보낸 실행은 터미널에서 17.5초, Compare에서 15.43초입니다.
- `measurements/`의 중앙값(고치기 전 다섯 번, 고친 뒤 다섯 번)은 마지막 요약 카드의 내레이션만 말합니다.

## 확인하지 못한 것

- 영상을 만든 사람이 소리를 들을 수 없었으므로, 내레이션의 발음은 귀로 확인하지 않았습니다. 소리가 계획한 시각에 나오는지와 크기는 플러그인의 `audit`이 확인했습니다.
