# 에이전트 텔레메트리 (Agent Telemetry)

<!-- The agreed words of the deck, one line per block of text. `content.py check index.html content.md` compares them with the deck. -->

## 1. 제목

- 에이전트 텔레메트리 (Agent Telemetry)
- AgentCore Runtime에 올리고, CloudWatch Omni로 찾고, Claude Code로 고칩니다
- 며칠이 몇 분이 됐습니다. 그런데 어떤 질문은 아직 느리고 비쌉니다. 그 몇 분 안을 들여다봅니다.
- Gonsoo Moon · Sr. AI/ML Specialist Solutions Architect, AWS
- 2026-12-08

## 2. 구성

- 구성 · 데모 · 결과 · 시작
- 질문은 두 에이전트를 지나고, 실행 기록은 CloudWatch에 쌓입니다
- 그림: 구성도: 엔지니어의 설계 질문이 AgentCore Runtime의 문서 에이전트와 코드 에이전트를 지나 Amazon Bedrock의 모델을 호출하고, 두 에이전트의 스팬이 Amazon CloudWatch의 GenAI Observability와 CloudWatch Omni로 전송되며, Claude Code가 스팬을 조회하고 수정본을 배포합니다
> 노트: 표준 문서와 사내 코드가 따로 있어, 설계 질문 하나에 두 에이전트가 함께 답합니다.
> 노트: 답은 맞는데 어떤 질문은 느리고 비쌉니다. 어느 에이전트의 어느 단계가 그런지 알아야 고칠 수 있습니다.
> 노트: 질문 처리(①②③): 엔지니어가 설계 질문을 문서 에이전트에 전달하면, 문서 에이전트는 표준 문서를 조회하고 코드 에이전트를 호출하며, 두 에이전트는 Amazon Bedrock의 모델을 호출합니다.
> 노트: 텔레메트리 전송(④): 두 에이전트는 실행의 단계마다 남긴 기록인 스팬을 Amazon CloudWatch로 전송하고, 그 스팬을 GenAI Observability와 CloudWatch Omni가 보여 줍니다.
> 노트: 원인 조회와 수정(⑤⑥): Claude Code가 aws-core 플러그인의 Omni skills로 스팬을 조회해 원인을 찾고, 고친 에이전트의 수정본을 배포합니다.

## 3. 영상

- 구성 · 데모 · 결과 · 시작
- 데모 영상: 느린 질문 하나를 찾아서 고칩니다
- 콘솔에서 알아채고, CloudWatch Omni에서 추적하고, Claude Code로 원인을 묻고 고칩니다
> 노트: 영상은 다섯 장입니다: 1. 실행, 2. 알아챔, 3. 추적, 4. 원인과 수정, 5. 확인.
> 노트: 콘솔의 GenAI Observability: 에이전트들이 어떤 상태입니까?
> 노트: CloudWatch Omni: 어느 질문이고, 시간이 어디로 갔습니까?
> 노트: Claude Code와 Omni skills: 왜 그랬고, 어떻게 고칩니까?

## 4. 결과

- 구성 · 데모 · 결과 · 시작
- 같은 질문이 더 빨리, 더 적은 토큰으로 끝납니다
- 수정 전 | 수정 후 | 변화
- 걸린 시간(초) | 47.1 | 12.6 | 73% 감소
- 총 토큰 | 780,422 | 8,261 | 99% 감소
- 도구 호출 | 39 | 4 | 90% 감소
- 바꾼 것은 코드 에이전트의 도구 하나입니다. 파일을 하나씩 읽던 것을 한 번에 검색합니다.
- 같은 질문을 전과 후에 각각 5번 실행한 중앙값입니다(us-west-2, Claude Sonnet 5.5, 2026-12-07). 실행마다의 값은 리포의 measurements 폴더에 있습니다.

## 5. 시작하기

- 구성 · 데모 · 결과 · 시작
- 여러분의 에이전트 하나로 PoC를 시작합니다
- 리포를 받아 그대로 돌려 봅니다
- 에이전트 하나를 Runtime에 올립니다
- 느린 질문 하나를 따라갑니다
- agent-telemetry-agentcore-omni-claude-code
> 노트: 1단계: deploy, invoke, measure 순서로 같은 결과를 다시 만듭니다.
> 노트: 2단계: 내용 기록, 환경 이름, Transaction Search 설정을 함께 넣습니다.
> 노트: 3단계: 콘솔에서 알아채고, Omni에서 추적하고, Claude Code로 원인을 묻습니다.
> 노트: 내용 기록: AWS_GENAI_CONTENT_EXTRACTION_OPT_OUT=true로 두어야 모델의 입력과 출력, 도구 호출의 내용이 스팬에 남습니다.
> 노트: 환경 이름: OTEL_RESOURCE_ATTRIBUTES에 deployment.environment.name을 넣으면 Omni가 환경별로 나눠 보여 줍니다.
> 노트: Transaction Search: 트레이스를 받는 계정과 리전에서 켭니다. 켜기 전에 보낸 트레이스는 검색되지 않습니다.
> 노트: 데모의 샘플 표준 문서와 샘플 코드는 이 데모를 위해 지어낸 것이며, 실제 표준이나 사내 코드가 아닙니다.
> 각주: 1. Send AI agent telemetry (Amazon CloudWatch 사용 설명서) — https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/omni-send-ai-agent-telemetry.html
> 각주: 2. Add observability to your Amazon Bedrock AgentCore resources (Amazon Bedrock AgentCore 개발자 안내서) — https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/observability-configure.html
