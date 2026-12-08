import time

from django.shortcuts import render

from chat.answer import generate_answer
from chat.performance import record_request
from chat.usage import log_usage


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
            started = time.perf_counter()
            try:
                result = generate_answer(question, event=event)
                answer, sources, cited = result.text, result.sources, result.cited
                record_request(
                    event=event,
                    question=question,
                    latency_ms=int((time.perf_counter() - started) * 1000),
                    success=True,
                )
                log_usage(event=event, question=question, success=True, source_count=len(sources))
            except Exception as exc:
                record_request(
                    event=event,
                    question=question,
                    latency_ms=int((time.perf_counter() - started) * 1000),
                    success=False,
                    error=str(exc),
                )
                log_usage(event=event, question=question, success=False)
                answer = "Unable to generate an answer. Please try again."

    return render(request, "chatbot/home.html", {
        "answer": answer,
        "sources": sources,
        "cited": cited,
        "question": question,
        "event": event,
    })