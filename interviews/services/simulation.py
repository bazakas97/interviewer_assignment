import random
from typing import Any

from .openai_client import OpenAITextClient

DEPARTMENTS = [
    "Sales",
    "Operations",
    "Customer Success",
    "Finance",
    "IT",
    "Marketing",
    "HR",
    "Product",
]

SENIORITY = ["Junior", "Mid-level", "Senior", "Lead", "Manager"]

CHALLENGES = [
    "manual reporting",
    "slow decision cycles",
    "unclear priorities",
    "tool fragmentation",
    "customer churn pressure",
    "hiring bottlenecks",
    "knowledge silos",
    "process inconsistency",
]


def create_persona(seed_index: int) -> dict[str, str]:
    rng = random.Random(seed_index)
    return {
        "department": rng.choice(DEPARTMENTS),
        "seniority": rng.choice(SENIORITY),
        "challenge": rng.choice(CHALLENGES),
    }


def transcript_to_text(transcript: list[dict[str, str]]) -> str:
    if not transcript:
        return "No prior exchange yet."

    lines = []
    for turn in transcript:
        lines.append(f"Interviewer: {turn['question']}")
        lines.append(f"Employee: {turn['answer']}")
    return "\n".join(lines)


def generate_question(
    client: OpenAITextClient,
    organization_name: str,
    transcript: list[dict[str, str]],
    question_number: int,
    max_questions: int,
    model: str,
) -> str:
    system_prompt = (
        "You are a business consultant interviewer. "
        "Ask one sharp follow-up question at a time to discover what the company "
        "must improve. Each question must be under 30 words and non-repetitive."
    )

    user_prompt = (
        f"Organization: {organization_name}\n"
        f"Question number: {question_number} of {max_questions}\n"
        "Interview transcript so far:\n"
        f"{transcript_to_text(transcript)}\n\n"
        "Generate the next best question only."
    )

    return client.generate_text(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        model=model,
        temperature=0.7,
        max_output_tokens=120,
    )


def generate_answer(
    client: OpenAITextClient,
    organization_name: str,
    persona: dict[str, str],
    transcript: list[dict[str, str]],
    question: str,
    model: str,
) -> str:
    system_prompt = (
        "You are an employee being interviewed. "
        "Respond honestly in 2-4 sentences with concrete company-specific detail."
    )

    user_prompt = (
        f"Organization: {organization_name}\n"
        f"Persona: {persona}\n"
        "Conversation so far:\n"
        f"{transcript_to_text(transcript)}\n\n"
        f"Interviewer question: {question}\n"
        "Answer as the employee."
    )

    return client.generate_text(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        model=model,
        temperature=0.8,
        max_output_tokens=220,
    )


def summarize_conversation(
    client: OpenAITextClient,
    organization_name: str,
    transcript: list[dict[str, str]],
    model: str,
) -> dict[str, Any]:
    system_prompt = (
        "You are an analyst summarizing interview transcripts into one board-level action."
    )

    user_prompt = (
        f"Organization: {organization_name}\n"
        "Transcript:\n"
        f"{transcript_to_text(transcript)}\n\n"
        "Return JSON with keys: key_action, action_theme, urgency_score, supporting_rationale. "
        "urgency_score must be an integer from 1 to 10."
    )

    data = client.generate_json(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        model=model,
        temperature=0.2,
        max_output_tokens=300,
    )

    urgency = int(data.get("urgency_score", 5))
    urgency = max(1, min(10, urgency))

    key_action = str(data.get("key_action", "Improve cross-functional operating rhythm.")).strip()
    action_theme = str(data.get("action_theme", "operational excellence")).strip()
    rationale = str(data.get("supporting_rationale", "Derived from employee feedback.")).strip()

    return {
        "key_action": key_action,
        "action_theme": action_theme,
        "urgency_score": urgency,
        "supporting_rationale": rationale,
    }


def simulate_conversation(
    client: OpenAITextClient,
    organization_name: str,
    conversation_index: int,
    question_count: int,
    interviewer_model: str,
    employee_model: str,
) -> dict[str, Any]:
    persona = create_persona(seed_index=conversation_index)
    transcript: list[dict[str, str]] = []

    for question_number in range(1, question_count + 1):
        question = generate_question(
            client=client,
            organization_name=organization_name,
            transcript=transcript,
            question_number=question_number,
            max_questions=question_count,
            model=interviewer_model,
        )

        answer = generate_answer(
            client=client,
            organization_name=organization_name,
            persona=persona,
            transcript=transcript,
            question=question,
            model=employee_model,
        )

        transcript.append(
            {
                "question_number": question_number,
                "question": question,
                "answer": answer,
            }
        )

    summary = summarize_conversation(
        client=client,
        organization_name=organization_name,
        transcript=transcript,
        model=interviewer_model,
    )

    return {
        "organization_name": organization_name,
        "employee_persona": persona,
        "transcript": transcript,
        **summary,
    }
