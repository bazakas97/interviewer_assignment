import base64
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase

from interviews.models import AnalysisSnapshot, Conversation


def _board_report_stub(mode: str) -> dict:
    return {
        "executive_summary": "Summary",
        "top_3_priorities": [
            {
                "rank": 1,
                "title": "Standardize planning rituals.",
                "theme": "operational planning",
                "why_now": "High urgency and frequency.",
                "owner": "COO",
                "success_metric": "Cycle time",
                "confidence": 0.78,
            }
        ],
        "tensions": [
            {
                "title": "Speed vs quality",
                "between": ["speed", "quality"],
                "impact": "Execution pressure",
                "board_move": "Approve trade-off framework",
                "confidence": 0.7,
            }
        ],
        "plan_30_60_90": {
            "30_days": ["Set KPI baseline"],
            "60_days": ["Run pilot"],
            "90_days": ["Scale rollout"],
        },
        "confidence_overall": 0.74,
        "generation_mode": mode,
    }


class BoardRecommendationAPITests(APITestCase):
    def setUp(self):
        self.url = reverse("board-recommendation")
        self.dashboard_url = reverse("board-dashboard")
        self.report_url = reverse("board-report")
        self.history_url = reverse("board-history")
        self.run_analysis_url = reverse("run-analysis")
        self.username = "api_user"
        self.password = "api_password"
        get_user_model().objects.create_user(
            username=self.username,
            password=self.password,
        )

        AnalysisSnapshot.objects.create(
            recommendation="Improve planning cadence (previous).",
            supporting_rationale="Older snapshot",
            most_common_theme="operational planning",
            conversations_analyzed=100,
            details={
                "top_themes": [
                    {"theme": "operational planning", "count": 30},
                    {"theme": "data-driven decision making", "count": 18},
                ],
                "top_actions": [
                    {
                        "label": "Standardize planning rituals.",
                        "count": 9,
                        "avg_urgency": 7.5,
                        "weighted_score": 69.1,
                        "theme": "operational planning",
                    }
                ],
                "board_report": _board_report_stub("deterministic"),
            },
        )

        AnalysisSnapshot.objects.create(
            recommendation="Improve cross-team planning cadence.",
            supporting_rationale="Most frequent and urgent interview theme.",
            most_common_theme="operational planning",
            conversations_analyzed=100,
            details={
                "top_themes": [
                    {"theme": "operational planning", "count": 33},
                    {"theme": "data-driven decision making", "count": 20},
                ],
                "top_actions": [
                    {
                        "label": "Standardize planning rituals.",
                        "count": 10,
                        "avg_urgency": 8,
                        "weighted_score": 80.5,
                        "theme": "operational planning",
                    },
                    {
                        "label": "Improve executive KPI dashboards.",
                        "count": 8,
                        "avg_urgency": 7,
                        "weighted_score": 56.5,
                        "theme": "data-driven decision making",
                    },
                ],
                "board_report": _board_report_stub("llm_enriched"),
            },
        )

        Conversation.objects.create(
            organization_name="Northstar Manufacturing Group",
            employee_persona={"department": "Operations", "role": "Plant Manager"},
            transcript=[{"question": "Q1", "answer": "Need better workflow automation."}],
            key_action="Automate reporting and integrate ERP dashboards.",
            action_theme="process optimization",
            urgency_score=8,
            supporting_rationale="Manual reporting slows decisions.",
        )
        Conversation.objects.create(
            organization_name="Northstar Manufacturing Group",
            employee_persona={"department": "Marketing", "role": "Team Lead"},
            transcript=[{"question": "Q1", "answer": "Siloed work hurts campaign speed."}],
            key_action="Improve cross-functional alignment across teams.",
            action_theme="cross-functional alignment",
            urgency_score=7,
            supporting_rationale="Too many handoff delays.",
        )

    def _auth(self):
        token = base64.b64encode(
            f"{self.username}:{self.password}".encode("utf-8")
        ).decode("utf-8")
        self.client.credentials(HTTP_AUTHORIZATION=f"Basic {token}")

    def test_authentication_required(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 401)

    def test_returns_snapshot_when_authenticated(self):
        self._auth()
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertIn("most_important_thing", response.json())
        self.assertFalse(response.json()["filtered_preview"])

    def test_dashboard_requires_authentication(self):
        response = self.client.get(self.dashboard_url)
        self.assertEqual(response.status_code, 401)

    def test_dashboard_renders_with_authentication(self):
        self._auth()
        response = self.client.get(self.dashboard_url)

        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        self.assertIn("Board Insight Dashboard", content)
        self.assertIn("Snapshot History And Comparison", content)

    def test_board_report_requires_authentication(self):
        response = self.client.get(self.report_url)
        self.assertEqual(response.status_code, 401)

    def test_board_report_returns_payload(self):
        self._auth()
        response = self.client.get(self.report_url)
        data = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertIn("top_3_priorities", data)
        self.assertIn("tensions", data)
        self.assertIn("plan_30_60_90", data)
        self.assertEqual(data["generation_mode"], "llm_enriched")

    def test_board_report_with_department_filter_returns_preview(self):
        self._auth()
        response = self.client.get(self.report_url, {"department": "Operations"})
        data = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertTrue(data["filtered_preview"])
        self.assertEqual(data["filters"]["department"], "Operations")
        self.assertEqual(data["generation_mode"], "deterministic")

    def test_board_history_requires_authentication(self):
        response = self.client.get(self.history_url)
        self.assertEqual(response.status_code, 401)

    def test_board_history_returns_snapshots(self):
        self._auth()
        response = self.client.get(self.history_url)
        data = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(data["count"], 2)
        self.assertIn("trend", data)
        self.assertIn("snapshots", data)

    def test_run_analysis_requires_authentication(self):
        response = self.client.post(self.run_analysis_url, {"limit": 10}, format="json")
        self.assertEqual(response.status_code, 401)

    @patch("interviews.views.call_command")
    def test_run_analysis_triggers_command(self, mock_call_command):
        self._auth()
        response = self.client.post(
            self.run_analysis_url,
            {
                "limit": 55,
                "no_llm_insights": True,
                "insight_model": "gpt-4.1-nano",
            },
            format="json",
        )
        data = response.json()

        self.assertEqual(response.status_code, 200)
        mock_call_command.assert_called_once_with(
            "analyze_conversations",
            limit=55,
            no_llm_insights=True,
            insight_model="gpt-4.1-nano",
        )
        self.assertEqual(data["status"], "ok")
        self.assertIn("latest_snapshot", data)

    def test_run_analysis_rejects_invalid_limit(self):
        self._auth()
        response = self.client.post(
            self.run_analysis_url,
            {"limit": "abc"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
