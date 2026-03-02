from rest_framework import status
from rest_framework.authentication import BasicAuthentication
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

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
