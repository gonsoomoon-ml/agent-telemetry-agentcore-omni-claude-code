# 데모 영상을 만든 방법

이 폴더는 약 7분짜리 데모 영상(1920×1080, 한국어 자막, 한국어 내레이션)을 만드는 스크립트와 그 재료를 담습니다.
영상은 두 에이전트를 Amazon Bedrock AgentCore Runtime에 올리고, 콘솔과 CloudWatch Omni에서 느리고 토큰을 많이 쓰는 질문을 찾고, Claude Code가 원인을 찾아 고친 뒤 숫자가 줄어드는 것을 보여 줍니다.

에이전트를 배포하고 테스트하는 데에는 이 폴더가 필요 없습니다. `demo_video/`를 뺀 리포의 나머지(`agents/`, `telemetry_demo/`, `scripts/`, `tests/`)만으로 충분합니다.

## 어떻게 만들었는지

- 화면은 모두 실제 시스템입니다. 테이크 8개(`10-run`, `20-console`, `30-omni-find`, `40-omni-trace`, `50-claude`, `70-rerun`, `71-omni-compare`, `72-claude-alert`)를 2026-12-07에 찍었습니다.
- 테이크 하나는 `demo_video/scenes/record.sh <테이크>`가 그 폴더의 `storyboard.mjs`대로 찍고, 찍은 뒤 화면의 글에 계정 번호, 이메일, 키, 가릴 낱말이 없는지 검사합니다.
- Claude Code 장면은 처음 몇 번 찍은 것을 쓰지 않았습니다. 권한을 묻는 질문의 모양이 실행할 때마다 달라져 테이크가 중간에 멈췄기 때문입니다.
- 그래서 운영자의 Claude Code는 허용 목록 밖의 호출을 묻지 않고 거절하는 모드(`dontAsk`)로 실행했습니다. 그 결과 거절된 명령 하나가 화면에 빨간 줄로 남았고, 내레이션이 그 사실을 말합니다.
- 자막, 내레이션, 카드, 강조 상자, 조각의 창은 모두 `demo_video/scripts/build.py` 한 파일에 있습니다. 글을 고칠 때는 이 파일만 고치고 다시 빌드합니다.
- 빌드 한 줄은 다음과 같습니다.

```bash
# demo-video 플러그인의 scripts 폴더와 Polly를 부를 리전을 먼저 내보냅니다
export DEMO_VIDEO_PLUGIN=<demo-video 플러그인의 scripts 폴더>
export AWS_REGION=us-west-2
python3 demo_video/scripts/build.py --voice    # 클립, 음성, 릴, 검사, 확인 페이지를 만듭니다
```

- 결과는 git에 올리지 않는 `demo_video/out/`에 생깁니다. 영상은 `out/reels/agent-telemetry-main-ko-voice.mp4`, 자막 파일은 같은 이름의 `.srt`, 검사 결과와 확인 페이지는 `out/reports/main-ko-voice/`입니다.
- 자막 파일은 플러그인의 `edit_demo.py subtitles`가 릴의 계획 파일과 내레이션 글에서 만듭니다.
- `demo_video/poster.png`는 `40-omni-trace`의 Timeline 화면에 제목을 얹은 한 장입니다.

## 다시 만들려면 필요한 도구

| 도구 | 쓰임 |
|---|---|
| demo-video 플러그인 ([claude-extensions](https://github.com/gonsoomoon-ml/claude-extensions/tree/main/plugins/demo-video), 1.8.0 이상) | 테이크를 찍는 `record_demo.mjs`, 조각을 자르고 자막과 상자를 입히는 `edit_demo.py clip`, 카드를 그리는 `make_cards.py`, 음성과 릴과 자막 파일을 만드는 `edit_demo.py`, 소리와 상자를 검사하는 `check_demo.py`를 씁니다. |
| Playwright | 브라우저를 띄워 콘솔, Omni, 운영자의 터미널 화면을 찍습니다(`PLAYWRIGHT_ROOT`). |
| ttyd | 운영자의 터미널을 브라우저 화면으로 보여 줍니다(`demo_video/tools/operator_pc/run.sh term`). |
| ffmpeg | 조각을 자르고, 속도를 바꾸고, 자막과 상자를 입히고, 릴을 이어 붙입니다. |
| Amazon Polly | 내레이션을 읽습니다(`Seoyeon`, `generative`, `ko-KR`). 빌드에서 AWS를 부르는 것은 이것뿐입니다. |
| 읽기 전용 역할 | 이미 있는 읽기 전용 IAM 역할로 콘솔에 로그인해 찍었습니다(`demo_video/tools/console_login.py`, `omni_session.mjs`). |
| `aws-core` 플러그인 | 운영자의 Claude Code가 이 플러그인의 Omni skills와 도구로 Omni에 쿼리를 보냅니다. |

테이크를 다시 찍으려면 에이전트가 배포되어 있어야 하고, 지금은 모두 지웠습니다. 테이크 없이 글만 고칠 때는 이미 찍은 `out/raw/`의 테이크로 다시 빌드합니다.

## 가린 것

- 어느 프레임에도 계정 번호, 사람 이름, 이메일, 호스트 이름이 없습니다.
- 녹화할 때 콘솔의 위쪽 막대(사람 이름과 역할 이름이 나오는 곳)와 Omni의 스페이스 이름을 가렸습니다.
- 가릴 낱말은 git에 올리지 않는 `out/session/private-words.txt`에 두었고, `record.sh`는 화면의 글에서 그 낱말을 찾으면 테이크를 남기지 않습니다.
- 운영자의 터미널은 이 서버의 사용자 이름과 호스트 이름이 보이지 않는 환경에서 실행했습니다.

## 속도와 잘라 낸 기다림

- 누르고 치는 구간은 1.25배로 보여 줍니다.
- 기다림(배포, 질문의 실행, Claude Code가 일하는 동안)은 따로 잘라 4배로 붙였습니다.
- 첫 배포에서 두 Runtime이 READY가 되기까지의 긴 기다림과, Claude Code가 코드 에이전트를 다시 배포하는 동안의 긴 기다림은 가운데를 잘라 냈습니다.

## 화면의 숫자

- 화면들은 같은 느린 질문의 서로 다른 실행을 보여 주므로, 고치기 전의 숫자가 화면마다 조금씩 다릅니다.
- `measurements/`의 중앙값(고치기 전 다섯 번, 고친 뒤 다섯 번)은 마지막 요약 카드의 내레이션만 말합니다.

## 확인하지 못한 것

- 영상을 만든 사람이 소리를 들을 수 없었으므로, 내레이션의 발음은 귀로 확인하지 않았습니다. 소리가 계획한 시각에 나오는지와 크기는 플러그인의 `audit`이 확인했습니다.
