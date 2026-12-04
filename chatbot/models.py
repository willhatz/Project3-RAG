from django.db import models


class QueryLog(models.Model):
    """One question asked on the chat page, for the admin Usage tab (User Story 12)."""

    ANSWERED = "answered"
    UNCITED = "uncited"
    NO_SOURCES = "no_sources"
    ERROR = "error"
    STATUS_CHOICES = [
        (ANSWERED, "Answered with sources"),
        (UNCITED, "Answered, sources not cited"),
        (NO_SOURCES, "No relevant documents"),
        (ERROR, "Error"),
    ]

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    event = models.CharField(max_length=50)
    question = models.TextField()
    response_ms = models.PositiveIntegerField(help_text="Time taken to generate the answer, in milliseconds.")
    source_count = models.PositiveSmallIntegerField(default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.created_at:%Y-%m-%d %H:%M} · {self.event} · {self.response_ms} ms"
