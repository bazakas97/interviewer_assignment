import uuid

from django.db import models


class Conversation(models.Model):
    conversation_uid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    organization_name = models.CharField(max_length=255)
    employee_persona = models.JSONField(default=dict)
    transcript = models.JSONField(default=list)
    key_action = models.CharField(max_length=500)
    action_theme = models.CharField(max_length=120)
    urgency_score = models.PositiveSmallIntegerField(default=5)
    supporting_rationale = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.organization_name} / {self.action_theme} / {self.conversation_uid}"


class AnalysisSnapshot(models.Model):
    recommendation = models.TextField()
    supporting_rationale = models.TextField(blank=True)
    most_common_theme = models.CharField(max_length=120, blank=True)
    conversations_analyzed = models.PositiveIntegerField(default=0)
    details = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Analysis {self.created_at.isoformat()}"
