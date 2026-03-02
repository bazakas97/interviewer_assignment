import json
import os
import re
from typing import Any

from openai import OpenAI


class OpenAITextClient:
    def __init__(self, api_key: str | None = None, default_model: str | None = None):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("OPENAI_API_KEY is required.")

        self.default_model = default_model or os.getenv("OPENAI_MODEL", "gpt-4.1-nano")
        self.client = OpenAI(api_key=self.api_key)

    def generate_text(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        temperature: float = 0.7,
        max_output_tokens: int = 400,
    ) -> str:
        selected_model = model or self.default_model

        try:
            response = self.client.responses.create(
                model=selected_model,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
                input=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            )
            text = getattr(response, "output_text", "")
            if text:
                return text.strip()
        except Exception:
            # Fallback to chat completions for compatibility.
            pass

        response = self.client.chat.completions.create(
            model=selected_model,
            temperature=temperature,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )

        return (response.choices[0].message.content or "").strip()

    def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        temperature: float = 0.2,
        max_output_tokens: int = 450,
    ) -> dict[str, Any]:
        full_user_prompt = (
            f"{user_prompt}\n\nReturn strictly valid JSON. Do not wrap in markdown fences."
        )
        raw = self.generate_text(
            system_prompt=system_prompt,
            user_prompt=full_user_prompt,
            model=model,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        )

        return self._extract_json(raw)

    @staticmethod
    def _extract_json(raw: str) -> dict[str, Any]:
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            pass

        match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
        if not match:
            raise ValueError(f"Model output did not contain JSON: {raw}")

        return json.loads(match.group(0))
