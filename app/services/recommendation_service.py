"""Service layer for Gemini-powered recipe recommendation."""

import logging

import google.generativeai as genai

from app.models.inventory import InventoryItem
from app.prompts.recipe_prompt import build_contextual_question_prompt, build_recipe_prompt

logger = logging.getLogger(__name__)


class RecommendationService:
    """Calls Gemini with structured prompt text and returns recipe output."""

    def __init__(self, api_key: str, model_name: str) -> None:
        self.api_key = api_key
        self.model_name = model_name
        if api_key:
            genai.configure(api_key=api_key)

    def generate_recipe(
        self,
        items: list[InventoryItem],
        recent_meals: list[str] | None = None,
        extra_request: str | None = None,
    ) -> str:
        """Generate one budget recipe from current inventory items."""
        if not items:
            return "등록된 재료가 없어 추천할 수 없습니다. 먼저 `!등록`으로 재료를 추가해 주세요."

        if not self.api_key:
            return "GEMINI_API_KEY가 설정되지 않아 추천을 생성할 수 없습니다."

        prompt = build_recipe_prompt(
            items,
            recent_meals=recent_meals,
            extra_request=extra_request,
        )

        try:
            model = genai.GenerativeModel(self.model_name)
            response = model.generate_content(prompt)
            text = getattr(response, "text", None)
            if text and text.strip():
                return text.strip()
            return "Gemini 응답이 비어 있어 추천을 생성하지 못했습니다."
        except Exception as exc:  # noqa: BLE001
            logger.exception("Gemini recommendation failed: %s", exc)
            return "추천 생성에 실패했습니다. 잠시 후 다시 시도해 주세요."

    def ask_general(
        self,
        question: str,
        items: list[InventoryItem] | None = None,
        recent_meals: list[str] | None = None,
    ) -> str:
        """Handle a general Gemini question from Discord chat."""
        if not question.strip():
            return "질문 내용을 입력해 주세요. 예: !질문 냉장고 재료로 가능한 반찬 아이디어 3개"
        if not self.api_key:
            return "GEMINI_API_KEY가 설정되지 않아 답변을 생성할 수 없습니다."

        prompt = build_contextual_question_prompt(
            question=question,
            items=items or [],
            recent_meals=recent_meals,
        )

        try:
            model = genai.GenerativeModel(self.model_name)
            response = model.generate_content(prompt)
            text = getattr(response, "text", None)
            if text and text.strip():
                return text.strip()
            return "Gemini 응답이 비어 있어 답변을 생성하지 못했습니다."
        except Exception as exc:  # noqa: BLE001
            logger.exception("Gemini chat failed: %s", exc)
            return "답변 생성에 실패했습니다. 잠시 후 다시 시도해 주세요."
