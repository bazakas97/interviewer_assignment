from rest_framework import status
from rest_framework.authentication import BasicAuthentication
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django.shortcuts import render

from .models import AnalysisSnapshot


class HealthView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"status": "ok"})


class BoardRecommendationView(APIView):
    authentication_classes = [BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        snapshot = AnalysisSnapshot.objects.first()
        if snapshot is None:
            return Response(
                {
                    "detail": (
                        "No analysis snapshot exists yet. Run `python manage.py "
                        "run_assignment_pipeline` first."
                    )
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        payload = {
            "most_important_thing": snapshot.recommendation,
            "supporting_rationale": snapshot.supporting_rationale,
            "most_common_theme": snapshot.most_common_theme,
            "conversations_analyzed": snapshot.conversations_analyzed,
            "generated_at": snapshot.created_at,
            "details": snapshot.details,
        }
        return Response(payload)


class BoardDashboardView(APIView):
    authentication_classes = [BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        snapshot = AnalysisSnapshot.objects.first()
        if snapshot is None:
            return render(
                request,
                "interviews/board_dashboard.html",
                {"has_data": False},
                status=404,
            )

        details = snapshot.details or {}
        top_themes = details.get("top_themes", [])[:5]
        top_actions = details.get("top_actions", [])[:5]
        selected_action = details.get("selected_action", {})

        dominant_theme_count = 0
        if top_themes:
            dominant_theme_count = int(top_themes[0].get("count", 0))

        if snapshot.conversations_analyzed:
            theme_share_percent = round(
                (dominant_theme_count / snapshot.conversations_analyzed) * 100, 1
            )
        else:
            theme_share_percent = 0.0

        context = {
            "has_data": True,
            "snapshot": snapshot,
            "top_themes": top_themes,
            "top_actions": top_actions,
            "selected_action": selected_action,
            "theme_share_percent": theme_share_percent,
        }
        return render(request, "interviews/board_dashboard.html", context)
