from django.urls import path

from .views import BoardRecommendationView, HealthView

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path(
        "board-recommendation/",
        BoardRecommendationView.as_view(),
        name="board-recommendation",
    ),
]
