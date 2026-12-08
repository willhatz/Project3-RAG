from django.contrib import admin, messages
from django.template.response import TemplateResponse

from chat import knowledge_base
from chat.performance import summary
from chat.usage import usage_summary

from .models import ChatRequestMetric, KnowledgeBase, UsageLogEntry


@admin.register(ChatRequestMetric)
class ChatRequestMetricAdmin(admin.ModelAdmin):
    change_list_template = "admin/chatbot/chatrequestmetric/change_list.html"
    list_display = ("created_at", "event", "latency_ms", "success", "question_len", "error")
    list_filter = ("success", "event", "created_at")
    date_hierarchy = "created_at"
    readonly_fields = ("created_at", "event", "question_len", "latency_ms", "success", "error")

    def has_add_permission(self, request):
        return False

    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        extra_context["summary"] = summary()
        return super().changelist_view(request, extra_context=extra_context)


@admin.register(UsageLogEntry)
class UsageLogEntryAdmin(admin.ModelAdmin):
    change_list_template = "admin/chatbot/usagelogentry/change_list.html"
    list_display = ("created_at", "event", "question", "success", "source_count")
    list_filter = ("event", "success", "created_at")
    search_fields = ("question",)
    date_hierarchy = "created_at"
    readonly_fields = ("created_at", "event", "question", "success", "source_count")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        extra_context["usage"] = usage_summary()
        return super().changelist_view(request, extra_context=extra_context)


@admin.register(KnowledgeBase)
class KnowledgeBaseAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        reports = []
        if request.method == "POST" and self.has_change_permission(request):
            action = request.POST.get("action", "")
            try:
                if action == "clear":
                    knowledge_base.clear()
                    self.message_user(request, "Knowledge base cleared.", messages.SUCCESS)
                elif action in ("reload", "rebuild"):
                    reports = knowledge_base.reload(rebuild=action == "rebuild")
                    done = "rebuilt from scratch" if action == "rebuild" else "reloaded"
                    self.message_user(request, f"Knowledge base {done}.", messages.SUCCESS)
                else:
                    self.message_user(request, "Unknown action.", messages.ERROR)
            except Exception as exc:
                self.message_user(request, f"Action failed: {exc}", messages.ERROR)

        try:
            stats = knowledge_base.stats()
        except Exception as exc:
            stats = knowledge_base.KnowledgeBaseStats(0, {})
            self.message_user(request, f"Could not read knowledge base: {exc}", messages.ERROR)

        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": "Knowledge base",
            "stats": stats,
            "reports": reports,
            "can_change": self.has_change_permission(request),
        }
        return TemplateResponse(request, "admin/chatbot/knowledgebase/change_list.html", context)