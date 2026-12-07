import pytest

from chat import answer as answer_module
from chat.answer import generate_answer
from chat.prompts import classify_intent, select_system_prompt


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("How many people died during Cyclone Ditwah?", "factual"),
        ("Why were Tamil-speaking communities not given timely warnings?", "explanatory"),
        ("How are evacuation warnings distributed?", "explanatory"),
        ("Write a poem about the Valencia DANA response.", "creative"),
        ("¿Por qué no llegaron las alertas a tiempo?", "explanatory"),
        ("Escribe un cuento sobre la respuesta a la DANA.", "creative"),
        ("டிட்வா புயலுக்கு ஒரு கவிதை எழுதுங்கள்", "creative"),
        ("வெள்ள எச்சரிக்கைகள் ஏன் வழங்கப்படவில்லை?", "explanatory"),
    ],
)
def test_classifies_question_intent(question, expected):
    assert classify_intent(question) == expected


def test_prompts_have_distinct_styles_and_retain_evidence_constraints():
    prompts = {
        select_system_prompt("How many deaths were reported?"),
        select_system_prompt("Why were warnings delayed?"),
        select_system_prompt("Write a poem about the response."),
    }

    assert len(prompts) == 3
    assert all("ONLY" in prompt and "provided sources" in prompt for prompt in prompts)


def test_count_question_is_not_misclassified_as_explanation():
    assert classify_intent("How many people were displaced?") == "factual"


@pytest.mark.parametrize(
    ("question", "prompt_text"),
    [
        ("Why were warnings delayed during Cyclone Ditwah?", "Explain the requested cause"),
        ("Write a poem about Cyclone Ditwah.", "requested creative format"),
    ],
)
def test_selected_intent_prompt_is_sent_to_the_model(question, prompt_text, monkeypatch):
    calls = []

    def fake_ask(system, message):
        calls.append((system, message))
        return "The documents provide relevant information [1]."

    monkeypatch.setattr(answer_module, "ask", fake_ask)
    monkeypatch.setattr(
        answer_module,
        "retrieve",
        lambda question, event, limit: [
            {"text": "Disaster response information.", "metadata": {"title": "Report"}}
        ],
    )

    generate_answer(question)

    assert prompt_text in calls[0][0]
