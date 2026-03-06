from types import SimpleNamespace

from django.core.management import call_command
from django.shortcuts import render
from django.utils import timezone
from rest_framework import status
from rest_framework.authentication import BasicAuthentication
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import AnalysisSnapshot, Conversation
from .services.analysis import build_recommendation, canonical_theme
from .services.board_insights import build_board_report, build_fallback_report_from_details

PIE_COLORS = [
    "#0f766e",
    "#1d9d8e",
    "#49b9aa",
    "#b6652a",
    "#d98d42",
    "#8e9d99",
]


def _request_param(request, key: str) -> str:
    params = getattr(request, "query_params", None)
    if params is not None:
        value = params.get(key)
    else:
        value = request.GET.get(key)
    return str(value or "").strip()


def _as_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(value)


def _safe_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _shorten(value: str, limit: int = 120) -> str:
    text = str(value or "").strip()
    if len(text) <= limit:
        return text
    return f"{text[: limit - 1].rstrip()}..."


def _conversation_department(conversation: Conversation) -> str:
    persona = conversation.employee_persona or {}
    department = str(persona.get("department", "Unknown")).strip()
    return department or "Unknown"


def _conversation_theme(conversation: Conversation) -> str:
    return canonical_theme(
        conversation.action_theme or "",
        conversation.key_action or "",
    )


def _apply_conversation_filters(
    conversations: list[Conversation],
    department_filter: str,
    theme_filter: str,
) -> list[Conversation]:
    filtered = conversations
    if department_filter:
        target_department = department_filter.casefold()
        filtered = [
            c
            for c in filtered
            if _conversation_department(c).casefold() == target_department
        ]
    if theme_filter:
        target_theme = theme_filter.casefold()
        filtered = [
            c
            for c in filtered
            if _conversation_theme(c).casefold() == target_theme
        ]
    return filtered


def _build_theme_pie(
    top_themes: list[dict],
    total_count: int,
) -> tuple[list[dict], str]:
    if total_count <= 0 or not top_themes:
        return [], "conic-gradient(#e3ebe8 0% 100%)"

    segments = []
    tracked_count = 0
    for index, theme in enumerate(top_themes[:5]):
        count = int(theme.get("count", 0))
        if count <= 0:
            continue
        tracked_count += count
        segments.append(
            {
                "theme": theme.get("theme", "unknown"),
                "count": count,
                "color": PIE_COLORS[index % len(PIE_COLORS)],
            }
        )

    remainder = max(total_count - tracked_count, 0)
    if remainder:
        segments.append(
            {
                "theme": "other themes",
                "count": remainder,
                "color": "#c6d3ce",
            }
        )

    gradient_parts = []
    cursor = 0.0
    for segment in segments:
        raw_percent = (segment["count"] / total_count) * 100
        segment["percent"] = round(raw_percent, 1)
        end = min(100.0, cursor + raw_percent)
        gradient_parts.append(
            f"{segment['color']} {cursor:.3f}% {end:.3f}%"
        )
        cursor = end

    if cursor < 100.0:
        gradient_parts.append(f"#e3ebe8 {cursor:.3f}% 100%")

    gradient = f"conic-gradient({', '.join(gradient_parts)})"
    return segments, gradient


def _snapshot_details_and_report(snapshot: AnalysisSnapshot) -> tuple[dict, dict]:
    details = snapshot.details or {}
    board_report = details.get("board_report") or build_fallback_report_from_details(
        details,
        snapshot,
    )
    return details, board_report


def _build_filtered_analysis_payload(
    department_filter: str,
    theme_filter: str,
) -> dict | None:
    if not department_filter and not theme_filter:
        return None

    conversations = list(Conversation.objects.all())
    filtered_conversations = _apply_conversation_filters(
        conversations,
        department_filter,
        theme_filter,
    )
    if not filtered_conversations:
        raise ValueError("No conversations matched the selected filters.")

    analysis = build_recommendation(filtered_conversations)
    board_report = build_board_report(
        conversations=filtered_conversations,
        analysis_payload=analysis,
        use_llm=False,
    )
    analysis.setdefault("details", {})["board_report"] = board_report

    return {
        "recommendation": analysis["recommendation"],
        "supporting_rationale": analysis["supporting_rationale"],
        "most_common_theme": analysis["most_common_theme"],
        "conversations_analyzed": analysis["conversations_analyzed"],
        "created_at": timezone.now(),
        "details": analysis["details"],
        "board_report": board_report,
        "filters": {
            "department": department_filter or None,
            "theme": theme_filter or None,
        },
        "filtered": True,
    }


def _history_payload(limit: int = 8) -> tuple[list[dict], dict | None]:
    snapshots = list(AnalysisSnapshot.objects.all()[:limit])
    history = []
    for snapshot in snapshots:
        _, board_report = _snapshot_details_and_report(snapshot)
        history.append(
            {
                "id": snapshot.id,
                "created_at": snapshot.created_at,
                "mode": board_report.get("generation_mode", "unknown"),
                "confidence": _safe_float(board_report.get("confidence_overall")),
                "most_common_theme": snapshot.most_common_theme,
                "conversations_analyzed": snapshot.conversations_analyzed,
                "recommendation_short": _shorten(snapshot.recommendation, 110),
            }
        )

    trend = None
    if len(history) >= 2:
        latest = history[0]
        previous = history[1]
        confidence_delta = None
        if latest["confidence"] is not None and previous["confidence"] is not None:
            confidence_delta = round(latest["confidence"] - previous["confidence"], 2)
        trend = {
            "latest_id": latest["id"],
            "previous_id": previous["id"],
            "theme_changed": latest["most_common_theme"] != previous["most_common_theme"],
            "confidence_delta": confidence_delta,
            "mode_changed": latest["mode"] != previous["mode"],
        }

    return history, trend


class HealthView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"status": "ok"})


class BoardRecommendationView(APIView):
    authentication_classes = [BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        department_filter = _request_param(request, "department")
        theme_filter = _request_param(request, "theme")

        try:
            filtered_payload = _build_filtered_analysis_payload(
                department_filter,
                theme_filter,
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_404_NOT_FOUND)

        if filtered_payload:
            return Response(
                {
                    "most_important_thing": filtered_payload["recommendation"],
                    "supporting_rationale": filtered_payload["supporting_rationale"],
                    "most_common_theme": filtered_payload["most_common_theme"],
                    "conversations_analyzed": filtered_payload["conversations_analyzed"],
                    "generated_at": filtered_payload["created_at"],
                    "details": filtered_payload["details"],
                    "board_report": filtered_payload["board_report"],
                    "filters": filtered_payload["filters"],
                    "filtered_preview": True,
                }
            )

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

        details, board_report = _snapshot_details_and_report(snapshot)
        return Response(
            {
                "most_important_thing": snapshot.recommendation,
                "supporting_rationale": snapshot.supporting_rationale,
                "most_common_theme": snapshot.most_common_theme,
                "conversations_analyzed": snapshot.conversations_analyzed,
                "generated_at": snapshot.created_at,
                "details": details,
                "board_report": board_report,
                "filtered_preview": False,
            }
        )


class BoardDashboardView(APIView):
    authentication_classes = [BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        all_conversations = list(Conversation.objects.all())
        department_filter = _request_param(request, "department")
        theme_filter = _request_param(request, "theme")

        department_options = sorted(
            {_conversation_department(c) for c in all_conversations},
            key=str.casefold,
        )
        theme_options = sorted(
            {_conversation_theme(c) for c in all_conversations},
            key=str.casefold,
        )

        history, trend = _history_payload(limit=8)

        snapshot = AnalysisSnapshot.objects.first()
        filters_active = bool(department_filter or theme_filter)
        data_scope = "Persisted latest snapshot"

        if filters_active:
            filtered_conversations = _apply_conversation_filters(
                all_conversations,
                department_filter,
                theme_filter,
            )
            if not filtered_conversations:
                return render(
                    request,
                    "interviews/board_dashboard.html",
                    {
                        "has_data": False,
                        "message": "No conversations matched the selected filters.",
                        "department_options": department_options,
                        "theme_options": theme_options,
                        "selected_department": department_filter,
                        "selected_theme": theme_filter,
                        "history": history,
                        "trend": trend,
                    },
                    status=404,
                )

            analysis = build_recommendation(filtered_conversations)
            board_report = build_board_report(
                conversations=filtered_conversations,
                analysis_payload=analysis,
                use_llm=False,
            )
            analysis.setdefault("details", {})["board_report"] = board_report
            details = analysis["details"]
            snapshot_like = SimpleNamespace(
                id=None,
                created_at=timezone.now(),
                recommendation=analysis["recommendation"],
                supporting_rationale=analysis["supporting_rationale"],
                most_common_theme=analysis["most_common_theme"],
                conversations_analyzed=analysis["conversations_analyzed"],
            )
            snapshot = snapshot_like
            data_scope = "Filtered live preview (deterministic)"
        elif snapshot is None and all_conversations:
            analysis = build_recommendation(all_conversations)
            board_report = build_board_report(
                conversations=all_conversations,
                analysis_payload=analysis,
                use_llm=False,
            )
            analysis.setdefault("details", {})["board_report"] = board_report
            details = analysis["details"]
            snapshot = SimpleNamespace(
                id=None,
                created_at=timezone.now(),
                recommendation=analysis["recommendation"],
                supporting_rationale=analysis["supporting_rationale"],
                most_common_theme=analysis["most_common_theme"],
                conversations_analyzed=analysis["conversations_analyzed"],
            )
            data_scope = "Live preview (no persisted snapshot found)"
        elif snapshot is None:
            return render(
                request,
                "interviews/board_dashboard.html",
                {
                    "has_data": False,
                    "message": (
                        "No analysis snapshot is available yet. Run "
                        "`python manage.py run_assignment_pipeline` first."
                    ),
                    "department_options": department_options,
                    "theme_options": theme_options,
                    "selected_department": department_filter,
                    "selected_theme": theme_filter,
                    "history": history,
                    "trend": trend,
                },
                status=404,
            )
        else:
            details, board_report = _snapshot_details_and_report(snapshot)

        top_themes = details.get("top_themes", [])[:5]
        top_actions = details.get("top_actions", [])[:5]
        selected_action = details.get("selected_action", {})
        top_priorities = board_report.get("top_3_priorities", [])
        tensions = board_report.get("tensions", [])
        plan_30_60_90 = board_report.get(
            "plan_30_60_90",
            {"30_days": [], "60_days": [], "90_days": []},
        )

        dominant_theme_count = int(top_themes[0].get("count", 0)) if top_themes else 0
        if snapshot.conversations_analyzed:
            theme_share_percent = round(
                (dominant_theme_count / snapshot.conversations_analyzed) * 100,
                1,
            )
        else:
            theme_share_percent = 0.0

        theme_pie_segments, theme_pie_gradient = _build_theme_pie(
            top_themes,
            int(snapshot.conversations_analyzed),
        )

        context = {
            "has_data": True,
            "snapshot": snapshot,
            "top_themes": top_themes,
            "top_actions": top_actions,
            "selected_action": selected_action,
            "theme_share_percent": theme_share_percent,
            "board_report": board_report,
            "top_priorities": top_priorities,
            "tensions": tensions,
            "plan_30_60_90": plan_30_60_90,
            "theme_pie_segments": theme_pie_segments,
            "theme_pie_gradient": theme_pie_gradient,
            "department_options": department_options,
            "theme_options": theme_options,
            "selected_department": department_filter,
            "selected_theme": theme_filter,
            "filters_active": filters_active,
            "data_scope": data_scope,
            "history": history,
            "trend": trend,
        }
        return render(request, "interviews/board_dashboard.html", context)


class BoardReportView(APIView):
    authentication_classes = [BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        department_filter = _request_param(request, "department")
        theme_filter = _request_param(request, "theme")
        try:
            filtered_payload = _build_filtered_analysis_payload(
                department_filter,
                theme_filter,
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_404_NOT_FOUND)

        if filtered_payload:
            return Response(
                {
                    "generated_at": filtered_payload["created_at"],
                    "most_common_theme": filtered_payload["most_common_theme"],
                    "conversations_analyzed": filtered_payload["conversations_analyzed"],
                    "filters": filtered_payload["filters"],
                    "filtered_preview": True,
                    **filtered_payload["board_report"],
                }
            )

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

        _, board_report = _snapshot_details_and_report(snapshot)
        return Response(
            {
                "generated_at": snapshot.created_at,
                "most_common_theme": snapshot.most_common_theme,
                "conversations_analyzed": snapshot.conversations_analyzed,
                "filtered_preview": False,
                **board_report,
            }
        )


class BoardHistoryView(APIView):
    authentication_classes = [BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        history, trend = _history_payload(limit=12)
        if not history:
            return Response(
                {
                    "detail": (
                        "No analysis snapshots exist yet. Run "
                        "`python manage.py run_assignment_pipeline` first."
                    )
                },
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(
            {
                "count": len(history),
                "trend": trend,
                "snapshots": history,
            }
        )


class RunAnalysisView(APIView):
    authentication_classes = [BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        raw_limit = request.data.get("limit", 100)
        try:
            limit = max(1, int(raw_limit))
        except (TypeError, ValueError):
            return Response(
                {"detail": "`limit` must be an integer >= 1."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        no_llm_insights = _as_bool(request.data.get("no_llm_insights", False))
        insight_model_raw = str(request.data.get("insight_model", "")).strip()
        insight_model = insight_model_raw or None

        command_kwargs = {"limit": limit}
        if no_llm_insights:
            command_kwargs["no_llm_insights"] = True
        if insight_model is not None:
            command_kwargs["insight_model"] = insight_model

        try:
            call_command("analyze_conversations", **command_kwargs)
        except Exception as exc:  # noqa: BLE001
            return Response(
                {"detail": f"Failed to run analysis: {exc}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        snapshot = AnalysisSnapshot.objects.first()
        if snapshot is None:
            return Response(
                {
                    "detail": (
                        "Analysis command finished but no snapshot was found."
                    )
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        _, board_report = _snapshot_details_and_report(snapshot)
        return Response(
            {
                "status": "ok",
                "triggered_command": "analyze_conversations",
                "options": {
                    "limit": limit,
                    "no_llm_insights": no_llm_insights,
                    "insight_model": insight_model,
                },
                "latest_snapshot": {
                    "id": snapshot.id,
                    "generated_at": snapshot.created_at,
                    "most_common_theme": snapshot.most_common_theme,
                    "conversations_analyzed": snapshot.conversations_analyzed,
                    "generation_mode": board_report.get("generation_mode", "unknown"),
                },
            }
        )
