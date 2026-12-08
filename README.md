# 에이전트 텔레메트리 (Agent Telemetry)

**AgentCore Runtime에 올리고, CloudWatch Omni로 찾고, Claude Code로 고칩니다**

<!-- links:start -->
한국어 | [English](README.en.md) | 웹 덱: 이 리포의 About에 있는 링크 | [영상 (YouTube)](https://youtu.be/ybavH_hyQBE)
<!-- links:end -->

AgentCore와 CloudWatch Omni를 활용한 에이전트 텔레메트리 데모입니다.

## 무엇을 보여 줍니까

- 에이전트 2개를 Amazon Bedrock AgentCore Runtime(에이전트 코드를 올려 실행하는 AWS의 관리형 실행 환경)에 올립니다. 문서 에이전트가 질문을 받고, 구현 위치는 코드 에이전트에게 묻습니다.
- Runtime에 올리면 실행 기록이 자동으로 CloudWatch에 남습니다. 요청 하나의 전체 기록을 트레이스(trace), 그 안의 한 단계(모델 호출 한 번, 도구 호출 한 번)를 스팬(span)이라고 합니다.
- 답은 맞지만 느리고 토큰(모델이 읽고 쓰는 글의 단위)을 많이 쓰는 질문 하나를 CloudWatch Omni(트레이스와 스팬을 조회하고 비교하고 경보를 거는 CloudWatch의 기능)에서 찾습니다.
- Claude Code가 Omni에서 원인을 찾고, 코드를 고쳐 다시 배포하고, 같은 문제가 다시 생기면 알려 줄 경보를 만듭니다.

샘플 데이터는 모두 지어낸 것입니다. 표준 문서(`agents/doc_agent/spec_docs.py`)와 사내 코드(`agents/code_agent/sample_repo/`의 C 소스)는 데모를 위해 만들었고, 실제 표준이나 회사의 코드가 아닙니다.

<!-- video:start -->
[![데모 영상](demo_video/poster.png)](https://youtu.be/ybavH_hyQBE)
https://youtu.be/ybavH_hyQBE
<!-- video:end -->

영상은 [demo_video/](demo_video/README.md)의 방법으로 만들었습니다. 영상은 웹 덱의 3장에서도 재생되고, 웹 덱의 링크는 이 리포의 About에 있습니다.

## 측정 결과

문제의 질문을 수정 전과 후에 각각 새 세션으로 5번 실행하고, Omni의 트레이스에서 읽은 숫자의 중앙값입니다(2026-12-07, `us-west-2`). 원본은 `measurements/before.json`, `measurements/after.json`입니다. 직접 실행하면 숫자가 달라집니다.

| | 수정 전 | 수정 후 |
|---|---|---|
| 트레이스 길이 | 47.1초 | 12.6초 |
| 총 토큰 | 780,422 | 8,261 |
| 모델 호출 | 39번 | 5번 |
| 도구 호출 | 39번 | 4번 |
| 코드 에이전트 입력 토큰 | 774,079 | 4,429 |

총 토큰은 94.5배 차이입니다. 수정 전의 코드 에이전트는 파일을 한 건씩 읽습니다(`read_file`). 읽은 파일이 대화에 쌓이므로 모델을 부를 때마다 입력 토큰이 커집니다. 수정 후에는 모든 파일을 한 번에 검색합니다(`search_code`). 샘플 코드의 호출 사슬(36개 파일, 파일마다 84–90줄)은 한 건씩 읽는 비용이 드러나도록 일부러 정한 크기입니다. 다른 코드에서는 차이의 크기가 달라집니다.

## 구성

```
 엔지니어
    │ 설계 질문 전달
    ▼
┌──────────────────────────┐   코드 에이전트 호출   ┌──────────────────────────┐
│ 문서 에이전트 (Runtime)   │ ───────────────────▶ │ 코드 에이전트 (Runtime)   │
│  · 표준 문서 조회         │ ◀─────────────────── │  · 사내 코드 파일 읽기    │
└───────────┬──────────────┘     구현 위치 반환     └───────────┬──────────────┘
            │ 모델 호출                                         │ 모델 호출
            └────────────▶  Amazon Bedrock (Claude Sonnet 5.5) ◀┘

  두 Runtime ── 스팬 전송(자동 계측) ──▶ CloudWatch
                                          ├─ 콘솔 GenAI Observability   운영자가 알아챔
                                          └─ CloudWatch Omni            운영자가 추적
                                                 ▲ 스팬 조회, 경보 생성
                                          Claude Code + Omni skills     개발자가 원인을 묻고 고침
```

## 준비물

- AWS 계정과 로컬 AWS 자격 증명. 리전은 `us-west-2`입니다.
- Amazon Bedrock에서 Claude Sonnet 5.5(`us.anthropic.claude-sonnet-5-5`) 모델 접근.
- [uv](https://docs.astral.sh/uv/)(Python 패키지와 가상 환경을 관리하는 도구).
- CloudWatch의 Transaction Search가 켜져 있어야 합니다([켜는 방법](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/observability-configure.html)). 꺼져 있으면 스팬이 Omni에 들어오지 않아 측정 파일이 만들어지지 않습니다. 이 데모는 이 설정을 바꾸지 않습니다.
- CloudWatch Omni 스페이스 하나. 데모는 스페이스를 만들지 않고 이미 있는 스페이스를 씁니다.
- 스크립트를 실행하는 자격 증명에는 아래 API를 부를 권한이 필요합니다. `scripts/deploy.py`, `destroy.py`, `alert.py`, `invoke.py`, `measure.py`가 부르는 것을 코드(`telemetry_demo/`)에서 뽑은 목록이며, 정책으로 만들어 테스트하지는 않았습니다.
  - Amazon S3: `s3:ListAllMyBuckets`, `s3:CreateBucket`, `s3:PutObject`, `s3:ListBucket`, `s3:DeleteObject`, `s3:DeleteBucket`
  - IAM: `iam:GetRole`, `iam:CreateRole`, `iam:PutRolePolicy`, `iam:PassRole`(Runtime에 실행 역할을 넘깁니다), `iam:DeleteRolePolicy`, `iam:DeleteRole`
  - AgentCore: `bedrock-agentcore:ListAgentRuntimes`, `bedrock-agentcore:CreateAgentRuntime`, `bedrock-agentcore:GetAgentRuntime`, `bedrock-agentcore:UpdateAgentRuntime`, `bedrock-agentcore:DeleteAgentRuntime`, `bedrock-agentcore:InvokeAgentRuntime`
  - CloudWatch Logs: `logs:DescribeLogGroups`, `logs:DeleteLogGroup`
  - CloudWatch Omni(boto3 클라이언트 `cloudwatchomni`, IAM 동작 이름을 확인하지 않아 API 이름으로 적습니다): `StartTelemetryQuerySession`, `StartTelemetryQuery`, `GetTelemetryQueryResults`, `StopTelemetryQuerySession`, `ListSpaces`, `ListAccessProfiles`, `CreateAlert`, `GetAlert`, `ListAlerts`, `DeleteAlert`
  - AWS STS: `GetCallerIdentity`(계정 번호를 읽습니다)

설정은 환경 변수로 넘깁니다. `.env.example`을 `.env`로 복사해 채우고 셸에 읽어 들입니다. `.env`는 git에 올라가지 않습니다.

```bash
cp .env.example .env    # 필요한 값을 채웁니다
set -a; source .env; set +a
```

- `DEMO_REGION`, `DEMO_MODEL_ID`: 비워 두면 기본값 `us-west-2`와 `us.anthropic.claude-sonnet-5-5`를 씁니다. 다른 값으로는 실행해 보지 않았습니다.
- `OMNI_SPACE_ID`, `OMNI_PROFILE_ID`: 경보를 만들 스페이스와 그 접근 프로필 `DefaultAccessProfileForAsyncWorkflows`의 ID입니다. 계정에 스페이스가 하나뿐이면 비워 두어도 스크립트가 찾습니다.

## 로컬에서 먼저 돌려 보기

코드 에이전트 하나를 이 컴퓨터에서 실제 모델로 실행합니다. AWS에 아무것도 만들지 않지만 모델 호출 비용은 듭니다.

```bash
uv sync
uv run python scripts/run_local.py code "우리 코드의 config/harq_params.h에서 HARQ 프로세스 수의 기본값은 어떤 상수로 정해져 있습니까?"
```

## 명령 순서

모든 스크립트는 리포 최상위에서 `uv run python scripts/<이름>.py`로 실행합니다. 출력에서 계정 번호는 가려집니다. 만든 리소스의 정보는 `.demo-state.json`(git에 올리지 않음)에 저장합니다.

```bash
uv sync                                                    # 의존성을 설치합니다
uv run python scripts/deploy.py                            # 버킷, 실행 역할 2개, Runtime 2개를 만듭니다
uv run python scripts/invoke.py --all                      # 질문 9개를 새 세션으로 하나씩 보냅니다
uv run python scripts/measure.py run --label before        # 문제의 질문을 5번 보내고 measurements/before.json을 씁니다
uv run python scripts/demo_state.py after                  # 코드 에이전트의 도구를 수정본으로 바꿉니다
uv run python scripts/deploy.py --only code_agent          # 코드 에이전트만 다시 배포합니다
uv run python scripts/measure.py run --label after         # measurements/after.json을 씁니다
uv run python scripts/measure.py compare                   # 두 중앙값과 토큰 비율을 출력합니다
uv run python scripts/alert.py create                      # 코드 에이전트 입력 토큰 경보를 만듭니다(기준 20,000)
uv run python scripts/alert.py status                      # 경보 상태(OK 또는 CRITICAL)를 출력합니다
uv run python scripts/destroy.py                           # 데모가 만든 것을 모두 지웁니다
```

- Runtime 하나가 준비되기까지 몇 분 걸립니다. 트레이스는 실행 뒤 몇 분이 지나야 Omni에 다 들어옵니다. `measure.py run`은 질문을 보내기 전에 Omni에 테스트 쿼리를 하나 보내고, 실패하면 질문을 보내지 않습니다. 그 뒤 실행마다 트레이스를 최대 15분 기다립니다. 한 실행이라도 다 들어오지 않으면 파일을 쓰지 않고 그 세션을 출력합니다.
- 처음에는 `uv run python scripts/measure.py run --label check --runs 1`로 한 번만 재서 트레이스가 Omni에 들어오는지 확인합니다. 기본값인 5번은 수정 전 상태에서 약 8달러입니다.
- `measure.py run`은 리포에 있는 측정 파일을 덮어씁니다. 다른 이름으로 남기려면 `--label`에 다른 이름을 줍니다(`compare`는 `before`와 `after`를 읽습니다).
- `scripts/demo_state.py before`는 코드를 수정 전으로 되돌리고, `scripts/demo_state.py status`는 지금 상태를 출력합니다.
- `scripts/alert.py delete`는 경보만 지웁니다. `destroy.py`도 경보를 지웁니다.
- `scripts/destroy.py`는 묻지 않고 바로 지웁니다. 이름으로 찾아 지우므로(Runtime `agenttelemetry_*`, 역할 `agenttelemetry-*-agent`, 버킷 `agenttelemetry-code-*`, Runtime의 로그 그룹, 경보 `agenttelemetry-code-agent-input-tokens`) 같은 계정에서 다른 사람이 배포한 이 데모도 함께 지워집니다. 그래서 한 계정에는 이 데모를 한 벌만 배포합니다. `deck/publish.sh`로 게시한 웹 덱은 지우지 않습니다. 웹 덱을 지우는 방법은 [deck/README.md](deck/README.md)에 있습니다.
- Claude Code가 플러그인의 도구로 다른 이름의 경보를 만들었다면 `destroy.py`는 그 경보를 지우지 않습니다. Omni에서 직접 지웁니다. 트레이스 데이터는 CloudWatch에 남습니다.
- 경보에는 알림 채널을 연결하지 않습니다. 상태만 바뀝니다.
- `scripts/set_links.py`는 이 리포를 공개한 사람이 쓰는 도구입니다. YouTube 영상의 주소는 이 README와 영어 README, 덱에 넣고, 리포의 주소는 덱에만 넣습니다(두 주소 모두 `links.json`에 함께 적힙니다). 덱의 주소는 리포의 파일에 적지 않고 이 리포의 About에 둡니다.

## `deploy`가 만드는 것

`us-west-2`에 아래 리소스가 생깁니다. 이름은 `telemetry_demo/config.py`에서 정합니다.

| 리소스 | 이름 | 개수 |
|---|---|---|
| S3 버킷(코드 패키지) | `agenttelemetry-code-` + 임의의 10자 | 1 |
| IAM 실행 역할 | `agenttelemetry-code-agent`, `agenttelemetry-doc-agent` | 2 |
| AgentCore Runtime | `agenttelemetry_code_agent`, `agenttelemetry_doc_agent` | 2 |
| CloudWatch 로그 그룹(Runtime이 로그를 쓰면서 만듦) | `/aws/bedrock-agentcore/runtimes/agenttelemetry_code_agent-`, `/aws/bedrock-agentcore/runtimes/agenttelemetry_doc_agent-`로 시작 | Runtime마다 |
| CloudWatch Omni 경보(`alert.py create`가 만듦) | `agenttelemetry-code-agent-input-tokens` | 1 |

모두 `destroy`가 지웁니다. 두 실행 역할 가운데 문서 에이전트의 역할만 코드 에이전트의 Runtime을 호출할 권한을 받습니다.

## Claude Code로 따라 하기

`deploy.py`와 `invoke.py --all`까지 수정 전 상태로 실행한 뒤, 리포 최상위에서 Claude Code를 엽니다. 리포의 `CLAUDE.md`가 리전과 출력 규칙을 Claude Code에 알려 줍니다.

1. Agent Toolkit for AWS의 `aws-core` 플러그인을 설치합니다. 이 플러그인은 Omni를 조회하는 스킬 `aws-core:aws-observability`와 MCP 서버를 줍니다. MCP 서버는 `uvx`로 실행되고 로컬 AWS 자격 증명으로 서명합니다. 마켓플레이스를 찾지 못한다는 메시지가 나오면 `/plugin marketplace add anthropics/claude-plugins-official`을 먼저 실행합니다.

   ```
   /plugin install aws-core@claude-plugins-official
   /reload-plugins
   ```

2. `prompts/`의 프롬프트 3개를 차례로 한 대화에 붙여 넣습니다.
   - `prompts/1-find-cause.md`: 최근 1시간에 가장 오래 걸린 트레이스를 찾고, 스팬별 시간을 표로 정리하고, 왜 느린지 설명하게 합니다.
   - `prompts/2-fix-and-redeploy.md`: 코드 에이전트의 도구를 묶음 검색으로 고치고, 테스트를 통과시킨 뒤 다시 배포하게 합니다. 리허설에서 Claude Code는 `scripts/deploy.py --only code_agent`를 실행했습니다.
   - `prompts/3-create-alert.md`: 코드 에이전트의 입력 토큰이 20,000을 넘으면 알려 주는 경보를 만들게 합니다. 리허설에서 Claude Code는 플러그인이 아니라 `scripts/alert.py create`로 경보를 만들었습니다.
3. Claude Code는 명령을 실행하기 전에 권한을 묻습니다. 내용을 읽고 허용합니다.

답은 실행할 때마다 조금씩 다릅니다. `demo/fix/`는 Claude Code 없이 따라 하는 사람을 위한 참고 답안입니다. `scripts/demo_state.py after`가 이 파일을 작업 파일(`agents/code_agent/code_tools.py`)에 복사합니다. `demo/before/`는 수정 전 원본입니다.

Claude Code가 고친 뒤에는 `REQUIRE_FIX=1 uv run pytest -q`로 확인합니다. 이 변수를 주면 작업 파일에 `search_code`가 없을 때 검색 테스트가 건너뛰지 않고 실패합니다.

## 테스트

```bash
uv run pytest -q    # AWS를 부르지 않는 테스트입니다
```

## 비용 안내

Claude Sonnet 5.5의 Anthropic API 정가인 입력 100만 토큰당 2달러, 출력 100만 토큰당 10달러로 계산했습니다(2026-12-07 기준). 측정한 5번 실행의 입력 토큰과 출력 토큰 중앙값을 썼습니다.

| | 입력 토큰 | 출력 토큰 | 한 번 실행의 모델 비용(추정) |
|---|---|---|---|
| 수정 전 | 776,342 | 3,686 | 약 1.6달러 |
| 수정 후 | 6,694 | 1,557 | 약 0.029달러 |

위 명령 순서를 그대로 따르면 문제의 질문을 수정 전 상태로 6번(`invoke.py --all`에서 1번, `measure.py run`에서 5번) 보내므로 모델 비용이 약 10달러입니다. 수정 전 한 번 실행은 1분 안에 입력 토큰 약 78만 개를 읽습니다. 이 모델의 Amazon Bedrock 분당 토큰 할당량이 낮으면 요청이 제한(throttling)됩니다.

정가로 낸 추정치입니다. 실제로 적용되는 가격은 Amazon Bedrock 가격 페이지에서 확인합니다. Runtime, CloudWatch, S3의 비용은 따로 듭니다. 다 본 뒤에는 `scripts/destroy.py`로 데모가 만든 것을 지웁니다.

## 라이선스

이 리포는 MIT No Attribution(MIT-0) 라이선스로 배포합니다([LICENSE](LICENSE)).
