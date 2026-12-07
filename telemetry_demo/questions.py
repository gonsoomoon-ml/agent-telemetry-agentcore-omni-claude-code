"""The questions the demo sends: eight ordinary ones first, then the one slow question."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Question:
    id: str  # "slow", "doc-1".."doc-5", "code-1".."code-3"
    kind: str  # "slow" | "doc" | "code-short"
    text: str


SLOW_TEXT = "재전송 타이머(HARQ)가 표준에서 어떻게 동작하고, 우리 코드의 어디에 구현되어 있습니까?"

QUESTIONS: tuple[Question, ...] = (
    # Answered from the standard alone (one topic of spec_docs.SPEC each); no code.
    Question("doc-1", "doc", "표준에서 하향링크 엔티티 하나는 HARQ 프로세스를 최대 몇 개까지 둘 수 있습니까?"),
    Question("doc-2", "doc", "표준에서 블록은 최대 몇 번까지 재전송되고, 마지막 재전송이 실패하면 어떻게 됩니까?"),
    Question("doc-3", "doc", "표준에서 수신기는 블록마다 확인 응답 피드백을 어떻게 보내고, 피드백이 오지 않으면 어떻게 처리합니까?"),
    Question("doc-4", "doc", "표준에서 소프트 컴바이닝은 무엇을 합치고, 언제 멈춥니까?"),
    Question("doc-5", "doc", "표준에서 그랜트의 새 데이터 지시자 비트는 무엇을 뜻합니까?"),
    # Each names one file of the sample code; reading that file answers it.
    Question("code-1", "code-short", "우리 코드의 config/harq_params.h에서 HARQ 프로세스 수의 기본값은 어떤 상수로 정해져 있습니까?"),
    Question("code-2", "code-short", "우리 코드의 sched/ul_scheduler.c에서 상향링크 그랜트는 어떤 함수가 어떤 순서로 줍니까?"),
    Question("code-3", "code-short", "우리 코드의 common/stats.c에서 운영자 콘솔의 카운터는 어떤 함수로 더하고 읽습니까?"),
    Question("slow", "slow", SLOW_TEXT),
)


def by_id(id: str) -> Question:
    for question in QUESTIONS:
        if question.id == id:
            return question
    raise KeyError(f"no such question: {id}")
