import json
import os
from types import SimpleNamespace
from typing import Any

from interviews.models import Conversation
from interviews.services.openai_client import OpenAITextClient


def _clean_text(value: Any, default: str) -> str:
    text = str(value or "").strip()
    return text or default


def _confidence(value: Any, default: float = 0.65) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        parsed = default
    return round(max(0.0, min(1.0, parsed)), 2)


def _owner_for_theme(theme: str) -> str:
    normalized = theme.lower()
    if "process" in normalized or "digital" in normalized:
        return "COO + CTO"
    if "cross" in normalized or "alignment" in normalized:
        return "COO + Chief of Staff"
    if "workforce" in normalized or "hiring" in normalized:
        return "CHRO"
    if "data" in normalized:
        return "CFO + Data Lead"
    if "customer" in normalized or "quality" in normalized:
        return "COO + Customer Success Lead"
    return "Executive Team"


def _metric_for_theme(theme: str) -> str:
    normalized = theme.lower()
    if "process" in normalized or "digital" in normalized:
        return "Cycle time and process-variance reduction"
    if "cross" in normalized or "alignment" in normalized:
        return "Decision lead-time and handoff error rate"
    if "workforce" in normalized or "hiring" in normalized:
        return "Time-to-productivity and attrition"
    if "data" in normalized:
        return "Forecast accuracy and dashboard adoption"
    if "customer" in normalized or "quality" in normalized:
        return "Customer churn and quality defect rate"
    return "Execution velocity against strategic priorities"


def _short_title(value: str, limit: int = 90) -> str:
    if len(value) <= limit:
        return value
    return f"{value[:limit - 1].rstrip()}..."


def build_fallback_report_from_details(
    details: dict[str, Any],
    snapshot_like: Any,
) -> dict[str, Any]:
    top_themes = list(details.get("top_themes", []))[:5]
    top_actions = list(details.get("top_actions", []))[:3]

    dominant_theme = _clean_text(
        top_themes[0].get("theme") if top_themes else getattr(snapshot_like, "most_common_theme", ""),
        "general improvement",
    )
    dominant_count = int(top_themes[0].get("count", 0)) if top_themes else 0
    conversations_analyzed = int(getattr(snapshot_like, "conversations_analyzed", 0))

    if not top_actions:
        top_actions = [
            {
                "label": _clean_text(
                    getattr(snapshot_like, "recommendation", ""),
                    "Create one focused cross-functional execution program.",
                ),
                "theme": dominant_theme,
                "avg_urgency": 7.0,
                "weighted_score": 7.0,
            }
        ]

    priorities = []
    for idx, action in enumerate(top_actions, start=1):
        title = _clean_text(action.get("label"), f"Priority {idx}")
        theme = _clean_text(action.get("theme"), dominant_theme)
        avg_urgency = float(action.get("avg_urgency", 7))
        weighted_score = float(action.get("weighted_score", avg_urgency))
        confidence = _confidence(0.55 + (avg_urgency / 20.0) + (idx * 0.03), default=0.7)
        priorities.append(
            {
                "rank": idx,
                "title": title,
                "theme": theme,
                "why_now": (
                    f"Signal strength {round(weighted_score, 2)} with urgency "
                    f"{round(avg_urgency, 2)}/10."
                ),
                "owner": _owner_for_theme(theme),
                "success_metric": _metric_for_theme(theme),
                "confidence": confidence,
            }
        )

    tensions = []
    if len(top_themes) >= 2:
        first_theme = _clean_text(top_themes[0].get("theme"), "execution speed")
        second_theme = _clean_text(top_themes[1].get("theme"), "operational control")
        tensions.append(
            {
                "title": f"{first_theme} vs {second_theme}",
                "between": [first_theme, second_theme],
                "impact": "Competing execution priorities can delay decisions and dilute focus.",
                "board_move": "Set one quarterly decision framework with explicit trade-off rules.",
                "confidence": _confidence(0.74),
            }
        )
    else:
        tensions.append(
            {
                "title": f"{dominant_theme} vs change capacity",
                "between": [dominant_theme, "change management load"],
                "impact": "Execution may stall if teams cannot absorb concurrent initiatives.",
                "board_move": "Phase rollout in waves and enforce owner-level checkpoints.",
                "confidence": _confidence(0.68),
            }
        )

    if len(top_themes) >= 3:
        second_theme = _clean_text(top_themes[1].get("theme"), "operational control")
        third_theme = _clean_text(top_themes[2].get("theme"), "customer value")
        tensions.append(
            {
                "title": f"{second_theme} vs {third_theme}",
                "between": [second_theme, third_theme],
                "impact": "Internal optimization and customer-facing needs may compete for resources.",
                "board_move": "Approve dual-track roadmap with fixed customer-impact KPIs.",
                "confidence": _confidence(0.66),
            }
        )

    lead_priority = priorities[0]["title"]
    plan = {
        "30_days": [
            f"Nominate owner for '{_short_title(lead_priority, 70)}'.",
            "Define baseline KPI and current-state performance.",
            "Approve scope, budget guardrails, and escalation path.",
        ],
        "60_days": [
            "Launch pilot in one department with weekly metrics review.",
            "Remove top two implementation blockers with executive sponsorship.",
            "Publish cross-functional execution playbook v1.",
        ],
        "90_days": [
            "Scale successful pilot practices organization-wide.",
            "Track KPI uplift versus baseline and report to board.",
            "Lock next-quarter roadmap based on measured impact.",
        ],
    }

    if conversations_analyzed > 0:
        dominance_ratio = dominant_count / conversations_analyzed
    else:
        dominance_ratio = 0.0

    executive_summary = (
        f"The interview corpus indicates a dominant focus on '{dominant_theme}'. "
        f"Board attention should concentrate on one lead priority, then sequence "
        f"execution to manage cross-theme tensions."
    )

    return {
        "executive_summary": executive_summary,
        "top_3_priorities": priorities[:3],
        "tensions": tensions[:3],
        "plan_30_60_90": plan,
        "confidence_overall": _confidence(0.58 + (0.35 * dominance_ratio), default=0.7),
        "generation_mode": "deterministic",
    }


def _sanitize_llm_report(raw: dict[str, Any], fallback: dict[str, Any]) -> dict[str, Any]:
    priorities = []
    for idx, item in enumerate(raw.get("top_3_priorities", [])[:3], start=1):
        priorities.append(
            {
                "rank": idx,
                "title": _clean_text(item.get("title"), fallback["top_3_priorities"][idx - 1]["title"]),
                "theme": _clean_text(item.get("theme"), fallback["top_3_priorities"][idx - 1]["theme"]),
                "why_now": _clean_text(item.get("why_now"), fallback["top_3_priorities"][idx - 1]["why_now"]),
                "owner": _clean_text(item.get("owner"), fallback["top_3_priorities"][idx - 1]["owner"]),
                "success_metric": _clean_text(
                    item.get("success_metric"),
                    fallback["top_3_priorities"][idx - 1]["success_metric"],
                ),
                "confidence": _confidence(
                    item.get("confidence"),
                    fallback["top_3_priorities"][idx - 1]["confidence"],
                ),
            }
        )

    if not priorities:
        priorities = fallback["top_3_priorities"]

    tensions = []
    for item in raw.get("tensions", [])[:3]:
        between = item.get("between", [])
        if not isinstance(between, list):
            between = []
        cleaned_between = [_clean_text(value, "unspecified") for value in between[:2]]
        if len(cleaned_between) < 2:
            cleaned_between = ["execution focus", "capacity constraints"]

        tensions.append(
            {
                "title": _clean_text(item.get("title"), "Competing execution priorities"),
                "between": cleaned_between,
                "impact": _clean_text(
                    item.get("impact"),
                    "Competing priorities may reduce implementation speed.",
                ),
                "board_move": _clean_text(
                    item.get("board_move"),
                    "Approve a single prioritization framework with explicit trade-offs.",
                ),
                "confidence": _confidence(item.get("confidence"), 0.68),
            }
        )

    if not tensions:
        tensions = fallback["tensions"]

    plan = raw.get("plan_30_60_90", {})
    if not isinstance(plan, dict):
        plan = {}
    plan_30_60_90 = {
        "30_days": [str(x) for x in plan.get("30_days", [])[:4]] or fallback["plan_30_60_90"]["30_days"],
        "60_days": [str(x) for x in plan.get("60_days", [])[:4]] or fallback["plan_30_60_90"]["60_days"],
        "90_days": [str(x) for x in plan.get("90_days", [])[:4]] or fallback["plan_30_60_90"]["90_days"],
    }

    return {
        "executive_summary": _clean_text(
            raw.get("executive_summary"),
            fallback["executive_summary"],
        ),
        "top_3_priorities": priorities,
        "tensions": tensions,
        "plan_30_60_90": plan_30_60_90,
        "confidence_overall": _confidence(raw.get("confidence_overall"), fallback["confidence_overall"]),
        "generation_mode": "llm_enriched",
    }


def _llm_enrich_report(
    conversations: list[Conversation],
    fallback_report: dict[str, Any],
    model: str | None = None,
) -> dict[str, Any]:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key.startswith("sk-"):
        return fallback_report

    client = OpenAITextClient(api_key=api_key)
    selected_model = model or os.getenv("OPENAI_MODEL", "gpt-4.1-nano")

    evidence = []
    for conversation in conversations[:12]:
        first_turn = conversation.transcript[0] if conversation.transcript else {}
        answer_excerpt = _clean_text(first_turn.get("answer"), "No excerpt available.")[:200]
        evidence.append(
            {
                "conversation_uid": str(conversation.conversation_uid),
                "department": conversation.employee_persona.get("department", "Unknown"),
                "theme": conversation.action_theme,
                "urgency": conversation.urgency_score,
                "key_action": conversation.key_action,
                "excerpt": answer_excerpt,
            }
        )

    system_prompt = (
        "You are a board advisory strategist. Produce concise, actionable executive insights. "
        "Return valid JSON only."
    )
    user_prompt = (
        "Refine this deterministic report into a stronger board narrative while keeping it factual.\n\n"
        f"Deterministic report seed:\n{json.dumps(fallback_report, ensure_ascii=True)}\n\n"
        f"Conversation evidence sample:\n{json.dumps(evidence, ensure_ascii=True)}\n\n"
        "Return JSON with keys: executive_summary, top_3_priorities, tensions, "
        "plan_30_60_90, confidence_overall. "
        "top_3_priorities entries need: title, theme, why_now, owner, success_metric, confidence. "
        "tensions entries need: title, between, impact, board_move, confidence. "
        "plan_30_60_90 needs arrays: 30_days, 60_days, 90_days."
    )

    raw = client.generate_json(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        model=selected_model,
        temperature=0.2,
        max_output_tokens=750,
    )
    return _sanitize_llm_report(raw, fallback_report)


def build_board_report(
    conversations: list[Conversation],
    analysis_payload: dict[str, Any],
    use_llm: bool = True,
    model: str | None = None,
) -> dict[str, Any]:
    details = analysis_payload.get("details", {})
    snapshot_like = SimpleNamespace(
        most_common_theme=analysis_payload.get("most_common_theme", ""),
        conversations_analyzed=analysis_payload.get("conversations_analyzed", len(conversations)),
        recommendation=analysis_payload.get("recommendation", ""),
    )
    fallback_report = build_fallback_report_from_details(details, snapshot_like)

    if not use_llm:
        return fallback_report

    try:
        return _llm_enrich_report(conversations, fallback_report, model=model)
    except Exception:
        return fallback_report
