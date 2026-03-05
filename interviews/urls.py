from django.urls import path

from .views import BoardDashboardView, BoardRecommendationView, BoardReportView, HealthView

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path(
        "board-recommendation/",
        BoardRecommendationView.as_view(),
        name="board-recommendation",
    ),
    path(
        "board-dashboard/",
        BoardDashboardView.as_view(),
        name="board-dashboard",
    ),
    path(
        "board-report/",
        BoardReportView.as_view(),
        name="board-report",
    ),
]
