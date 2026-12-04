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
    Source(2, "Hand-saved note", url="file:///data/manual/note.txt", language="ta", passage="Local text."),
]


def _post(monkeypatch, answer):
    monkeypatch.setattr(views, "generate_answer", lambda question, event: answer)
    request = RequestFactory().post("/", {"question": "How many died?", "event": "cyclone_ditwah"})
    return views.home(request).content.decode("utf-8")


def test_copy_answer_button_holds_the_plain_answer(monkeypatch):
    html = _post(monkeypatch, Answer("643 people died [1].\nSee https://x.example", SOURCES, cited=True))
    assert "Copy answer" in html
    assert 'data-copy-target="copy-answer-text"' in html
    # plain text (no <br> or <a> tags from the rendered version)
    assert '<textarea id="copy-answer-text" hidden readonly>643 people died [1].\nSee https://x.example</textarea>' in html
    assert "navigator.clipboard" in html


def test_copy_with_sources_lists_titles_and_web_links_only(monkeypatch):
    html = _post(monkeypatch, Answer("643 people died [1].", SOURCES, cited=True))
    assert "Copy with sources" in html
    start = html.index('id="copy-answer-with-sources"')
    block = html[start:html.index("</textarea>", start)]
    assert "Sources:" in block
    assert "[1] Cyclone update — The New Humanitarian (2025-12-18)" in block
    assert "https://tnh.example/a" in block
    assert "[2] Hand-saved note" in block and "file:///" not in block


def test_copied_text_is_escaped(monkeypatch):
    html = _post(monkeypatch, Answer("<script>alert(1)</script>"))
    assert "<textarea id=\"copy-answer-text\" hidden readonly>&lt;script&gt;alert(1)&lt;/script&gt;</textarea>" in html


def test_no_sources_means_only_plain_copy_button(monkeypatch):
    html = _post(monkeypatch, Answer("No relevant documents found."))
    assert "Copy answer" in html and "Copy with sources" not in html


def test_no_copy_buttons_before_a_question_is_asked():
    html = views.home(RequestFactory().get("/")).content.decode("utf-8")
    assert "copy-btn" not in html and "navigator.clipboard" not in html
