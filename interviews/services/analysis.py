import re
from collections import Counter
from statistics import mean

from interviews.models import Conversation

THEME_KEYWORDS = {
    "process and digital optimization": {
        "process",
        "workflow",
        "standard",
        "standardization",
        "automation",
        "digital",
        "tool",
        "system",
        "integration",
        "efficiency",
    },
    "cross-functional alignment": {
        "communication",
        "collaboration",
        "cross",
        "team",
        "alignment",
        "coordination",
        "silo",
        "prioritization",
    },
    "workforce capability and hiring": {
        "hiring",
        "talent",
        "training",
        "workforce",
        "skills",
        "onboarding",
        "retention",
        "staff",
    },
    "data-driven decision making": {
        "data",
        "analytics",
        "reporting",
        "decision",
        "forecast",
        "visibility",
        "dashboard",
    },
    "customer value and quality": {
        "customer",
        "churn",
        "retention",
        "quality",
        "satisfaction",
        "service",
        "experience",
    },
}


def normalize_label(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\s]", " ", value.lower())
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def action_tokens(value: str) -> list[str]:
    tokens = normalize_label(value).split()
    return [token for token in tokens if len(token) > 3]


def canonical_theme(raw_theme: str, raw_action: str) -> str:
    combined = f"{raw_theme} {raw_action}"
    tokens = set(action_tokens(combined))

    best_theme = None
    best_hits = 0
    for theme_name, keywords in THEME_KEYWORDS.items():
        hits = len(tokens.intersection(keywords))
        if hits > best_hits:
            best_hits = hits
            best_theme = theme_name

    if best_theme:
        return best_theme

    fallback = normalize_label(raw_theme) or "general improvement"
    words = fallback.split()[:4]
    return " ".join(words)


def build_recommendation(conversations: list[Conversation]) -> dict:
    if not conversations:
        raise ValueError("No conversations were supplied.")

    theme_counter: Counter[str] = Counter()
    action_bucket: dict[str, dict] = {}
    token_counter: Counter[str] = Counter()

    for conversation in conversations:
        raw_theme = conversation.action_theme or "General"
        theme = raw_theme.strip() or "General"
        raw_action = conversation.key_action.strip()
        normalized_theme = canonical_theme(theme, raw_action)

        theme_counter[normalized_theme] += 1

        normalized_action = normalize_label(raw_action)
        for token in action_tokens(raw_action):
            token_counter[token] += 1

        if normalized_action not in action_bucket:
            action_bucket[normalized_action] = {
                "label": raw_action,
                "count": 0,
                "urgency_scores": [],
                "theme": normalized_theme,
            }

        action_bucket[normalized_action]["count"] += 1
        action_bucket[normalized_action]["urgency_scores"].append(conversation.urgency_score)
        action_bucket[normalized_action]["theme"] = normalized_theme

    scored_actions = []
    for normalized_action, entry in action_bucket.items():
        avg_urgency = mean(entry["urgency_scores"])
        token_score = sum(token_counter[token] for token in action_tokens(normalized_action))
        weighted_score = (entry["count"] * avg_urgency) + (0.1 * token_score)
        scored_actions.append(
            {
                "label": entry["label"],
                "count": entry["count"],
                "avg_urgency": round(avg_urgency, 2),
                "weighted_score": round(weighted_score, 2),
                "theme": entry["theme"],
            }
        )

    top_themes = [
        {"theme": theme, "count": count}
        for theme, count in theme_counter.most_common(5)
    ]
    dominant_theme = top_themes[0]["theme"]

    dominant_theme_actions = [
        action for action in scored_actions if action["theme"] == dominant_theme
    ]
    dominant_theme_actions.sort(
        key=lambda item: (item["weighted_score"], item["avg_urgency"], item["count"]),
        reverse=True,
    )
    best = dominant_theme_actions[0]

    recommendation = (
        f"Prioritize this company-wide action: {best['label']}. "
        f"The dominant theme across interviews is '{dominant_theme}' "
        f"({top_themes[0]['count']}/{len(conversations)} conversations)."
    )

    rationale = (
        f"This recommendation is selected from the dominant theme and ranked by a combined "
        f"frequency/urgency keyword-weighted score ({best['weighted_score']})."
    )

    return {
        "recommendation": recommendation,
        "supporting_rationale": rationale,
        "most_common_theme": dominant_theme,
        "conversations_analyzed": len(conversations),
        "details": {
            "top_themes": top_themes,
            "top_actions": sorted(
                scored_actions,
                key=lambda item: (item["weighted_score"], item["count"]),
                reverse=True,
            )[:5],
            "selected_action": best,
        },
    }
