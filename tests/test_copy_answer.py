"""User Story 13: the end user can copy the chatbot's response."""

import os

import pytest

django = pytest.importorskip("django")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "webapp.settings")
django.setup()

from django.test import RequestFactory  # noqa: E402

from chat.sources import Answer, Source  # noqa: E402
from chatbot import views  # noqa: E402

SOURCES = [
    Source(1, "Cyclone update", url="https://tnh.example/a", publisher="The New Humanitarian",
           published="2025-12-18", language="en", passage="643 deaths.", cited=True),
]


def _post(monkeypatch, answer):
    monkeypatch.setattr(views, "generate_answer", lambda question, event: answer)
    monkeypatch.setattr(views, "record_request", lambda **kwargs: None)
    request = RequestFactory().post("/", {"question": "How many died?", "event": "cyclone_ditwah"})
    return views.home(request).content.decode("utf-8")


def test_answer_has_copy_button_with_plain_text(monkeypatch):
    html = _post(monkeypatch, Answer("643 people died [1].\nSee https://x.example", SOURCES, cited=True))
    assert "Copy answer" in html
    assert 'id="copy-answer-btn"' in html
    # the copied text is the plain answer, without the <br> / <a> tags of the rendered version
    assert ('<textarea id="copy-answer-text" hidden readonly>'
            "643 people died [1].\nSee https://x.example</textarea>") in html
    assert "navigator.clipboard" in html


def test_copied_text_is_escaped(monkeypatch):
    html = _post(monkeypatch, Answer("<script>alert(1)</script>"))
    assert ('<textarea id="copy-answer-text" hidden readonly>'
            "&lt;script&gt;alert(1)&lt;/script&gt;</textarea>") in html


def test_copy_button_shown_without_sources(monkeypatch):
    html = _post(monkeypatch, Answer("No relevant documents found."))
    assert "Copy answer" in html


def test_no_copy_button_before_a_question_is_asked():
    html = views.home(RequestFactory().get("/")).content.decode("utf-8")
    assert "copy-answer-btn" not in html and "navigator.clipboard" not in html
