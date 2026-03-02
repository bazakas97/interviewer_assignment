from django.contrib import admin

from .models import AnalysisSnapshot, Conversation


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = (
        "conversation_uid",
        "organization_name",
        "action_theme",
        "urgency_score",
        "created_at",
    )
    search_fields = ("organization_name", "action_theme", "key_action")


@admin.register(AnalysisSnapshot)
class AnalysisSnapshotAdmin(admin.ModelAdmin):
    list_display = (
        "created_at",
        "most_common_theme",
        "conversations_analyzed",
    )
    search_fields = ("most_common_theme", "recommendation")
