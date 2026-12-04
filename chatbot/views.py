import logging
import time

from django.contrib.auth.decorators import user_passes_test
from django.shortcuts import render

from chat.answer import generate_answer
from chat.catalog import EVENT_NAMES, list_articles

from .usage import DEFAULT_PERIOD, PERIODS, record_query, status_for, usage_summary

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
            failed = False
            started = time.perf_counter()
            try:
                result = generate_answer(question, event=event)
                answer, sources, cited = result.text, result.sources, result.cited
            except Exception:
                failed = True
                answer = "Unable to generate an answer. Please try again."
            response_ms = round((time.perf_counter() - started) * 1000)
            # Usage log for the admin Usage tab (User Story 12)
            record_query(question, event, response_ms, len(sources), status_for(sources, cited, failed))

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


@user_passes_test(_is_admin, login_url="login")
def usage(request):
    """Admin-only: how the chatbot is being used (number of queries, timestamps, response times)."""
    event = request.GET.get("event", "")
    if event not in ("cyclone_ditwah", "valencia_dana"):
        event = ""
    period = request.GET.get("period", DEFAULT_PERIOD)
    if period not in PERIODS:
        period = DEFAULT_PERIOD

    error = ""
    try:
        summary = usage_summary(event=event, period=period)
    except Exception:
        log.exception("Could not read the usage log")
        summary, error = {}, "Unable to read the usage log. Run `python manage.py migrate` and check the server log."

    return render(request, "chatbot/usage.html", {
        **summary,
        "events": [(key, EVENT_NAMES[key]) for key in ("cyclone_ditwah", "valencia_dana")],
        "event": event,
        "periods": [(key, label) for key, (label, _) in PERIODS.items()],
        "period": period,
        "error": error,
    })
