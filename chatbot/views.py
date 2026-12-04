import logging

from django.contrib.auth.decorators import user_passes_test
from django.shortcuts import render

from chat.answer import generate_answer
from chat.catalog import EVENT_NAMES, list_articles

log = logging.getLogger(__name__)


def home(request):
    answer = ""
    sources = []
    cited = False
    question = ""
    event = "cyclone_ditwah"

    if request.method == "POST":
        question = request.POST.get("question", "").strip()
        event = request.POST.get("event", "cyclone_ditwah")

        if event not in ("cyclone_ditwah", "valencia_dana"):
            event = "cyclone_ditwah"

        if question:
            try:
                result = generate_answer(question, event=event)
                answer, sources, cited = result.text, result.sources, result.cited
            except Exception:
                answer = "Unable to generate an answer. Please try again."

    return render(request, "chatbot/home.html", {
        "answer": answer,
        "sources": sources,      # documents the answer was generated from (User Story 4)
        "cited": cited,          # False: retrieved for the question but not cited in the answer
        "question": question,
        "event": event,
    })


def _is_admin(user) -> bool:
    return user.is_active and user.is_staff


@user_passes_test(_is_admin, login_url="login")
def database(request):
    """Admin-only: the articles stored in the knowledge base the chatbot answers from."""
    event = request.GET.get("event", "")
    if event not in EVENT_NAMES:
        event = ""

    error = ""
    try:
        articles = list_articles()
    except Exception:
        log.exception("Could not read the knowledge base")
        articles, error = [], "Unable to read the knowledge base. Check the server log."

    if event:
        articles = [a for a in articles if a.event == event]

    return render(request, "chatbot/database.html", {
        "articles": articles,
        "chunk_total": sum(a.chunks for a in articles),
        "events": list(EVENT_NAMES.items()),
        "event": event,
        "error": error,
    })
