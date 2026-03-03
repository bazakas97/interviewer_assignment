import base64

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase

from interviews.models import AnalysisSnapshot


class BoardRecommendationAPITests(APITestCase):
    def setUp(self):
        self.url = reverse("board-recommendation")
        self.dashboard_url = reverse("board-dashboard")
        self.username = "api_user"
        self.password = "api_password"
        get_user_model().objects.create_user(
            username=self.username,
            password=self.password,
        )

        AnalysisSnapshot.objects.create(
            recommendation="Improve cross-team planning cadence.",
            supporting_rationale="Most frequent and urgent interview theme.",
            most_common_theme="operational planning",
            conversations_analyzed=100,
            details={"top_themes": [{"theme": "operational planning", "count": 33}]},
        )

    def test_authentication_required(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 401)

    def test_returns_snapshot_when_authenticated(self):
        token = base64.b64encode(
            f"{self.username}:{self.password}".encode("utf-8")
        ).decode("utf-8")
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Basic {token}"
        )
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertIn("most_important_thing", response.json())

    def test_dashboard_requires_authentication(self):
        response = self.client.get(self.dashboard_url)
        self.assertEqual(response.status_code, 401)

    def test_dashboard_renders_with_authentication(self):
        token = base64.b64encode(
            f"{self.username}:{self.password}".encode("utf-8")
        ).decode("utf-8")
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Basic {token}"
        )
        response = self.client.get(self.dashboard_url)

        self.assertEqual(response.status_code, 200)
        self.assertIn("Board Insight Dashboard", response.content.decode("utf-8"))
