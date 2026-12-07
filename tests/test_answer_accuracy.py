"""Offline golden-question checks for answer facts and citation/source alignment."""

import pytest

from chat import answer as answer_module
from chat.answer import generate_answer
from chat.evaluation import GOLDEN_CASES, evaluate_response

REPLIES = (
    "As of 17 December, 643 deaths had been reported [1].",
    "Kandy recorded 118 deaths [2].",
)

MATCHES = [
    {
        "text": "As of 17 December the DMC reported 643 deaths from Cyclone Ditwah.",
        "metadata": {
            "url": "https://tnh.example/a",
            "title": "Lost in translation",
            "publisher": "The New Humanitarian",
            "published": "2025-12-18",
            "language": "en",
        },
    },
    {
        "text": "Kandy recorded 118 deaths.",
        "metadata": {
            "url": "https://dmc.example/1",
            "title": "DMC situation report",
            "published": "2025-12-03",
            "language": "en",
        },
    },
]


@pytest.mark.parametrize(
    ("case", "reply", "source"),
    [
        (GOLDEN_CASES[0], REPLIES[0], "Lost in translation"),
        (GOLDEN_CASES[1], REPLIES[1], "DMC situation report"),
    ],
    ids=("reported-total", "kandy-total"),
)
def test_known_questions_preserve_expected_facts_and_match_cited_source(
    case, reply, source, monkeypatch
):
    calls = []

    def fake_ask(system, message):
        calls.append((system, message))
        return reply

    monkeypatch.setattr(answer_module, "ask", fake_ask)
    monkeypatch.setattr(
        answer_module, "retrieve", lambda question, event, limit: MATCHES
    )

    result = generate_answer(case.question, event=case.event)
    evaluation = evaluate_response(case, result)

    assert evaluation.passed
    assert evaluation.missing_facts == ()
    assert result.cited is True
    assert len(result.sources) == 1
    assert result.sources[0].title == source
    assert f"SOURCE [{result.sources[0].number}]" in calls[0][1]


def test_evaluation_fails_for_missing_facts_or_uncited_response():
    case = GOLDEN_CASES[0]
    result = evaluate_response(case, answer_module.Answer("No source-backed answer."))

    assert result.passed is False
    assert result.missing_facts == case.expected_facts
