import collections

import sample_repo
from telemetry_demo.questions import QUESTIONS, SLOW_TEXT, by_id


def test_question_set():
    kinds = collections.Counter(q.kind for q in QUESTIONS)
    assert kinds == {"doc": 5, "code-short": 3, "slow": 1} and len({q.id for q in QUESTIONS}) == 9
    assert QUESTIONS[-1].id == "slow" and by_id("slow").text == SLOW_TEXT


def test_short_code_questions_name_one_file():
    for q in (q for q in QUESTIONS if q.kind == "code-short"):
        assert sum(path in q.text for path in sample_repo.FILES) == 1, q.id
