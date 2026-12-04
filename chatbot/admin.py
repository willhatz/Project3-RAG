from django.contrib import admin

from .models import QueryLog


@admin.register(QueryLog)
class QueryLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "event", "question", "response_ms", "source_count", "status")
    list_filter = ("event", "status", "created_at")
    search_fields = ("question",)
    date_hierarchy = "created_at"
    readonly_fields = [f.name for f in QueryLog._meta.fields]

    def has_add_permission(self, request):
        return False
