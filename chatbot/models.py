from django.db import models


class ChatRequestMetric(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    event = models.CharField(max_length=32, blank=True)
    question_len = models.PositiveIntegerField(default=0)
    latency_ms = models.PositiveIntegerField()
    success = models.BooleanField()
    error = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "performance metric"
        verbose_name_plural = "performance metrics"


class KnowledgeBase(models.Model):
    class Meta:
        managed = False
        default_permissions = ("view", "change")
        verbose_name = "knowledge base"
        verbose_name_plural = "knowledge base"