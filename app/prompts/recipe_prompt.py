"""Prompt templates for Gemini recipe recommendation and contextual Q&A."""

from app.models.inventory import InventoryItem


def _build_inventory_text(items: list[InventoryItem]) -> str:
    if not items:
        return "- 현재 등록된 재료가 없습니다."

    lines = [
        (
            f"- {item.item_name} | 수량: {item.amount} | 구매가: {item.price:,}원 | "
            f"구매일: {item.date} | 유통기한: {item.expiry_date or '미입력'}"
        )
        for item in items
    ]
    return "\n".join(lines)


def _build_meal_history_text(recent_meals: list[str] | None) -> str:
    if not recent_meals:
        return "- 최근 식사 기록이 없습니다."
    return "\n".join(f"- {name}" for name in recent_meals)


def build_recipe_prompt(
    items: list[InventoryItem],
    recent_meals: list[str] | None = None,
    extra_request: str | None = None,
) -> str:
    """Build recipe prompt from inventory, meal history, and optional user request."""
    inventory_text = _build_inventory_text(items)
    meal_history_text = _build_meal_history_text(recent_meals)
    extra_request_text = extra_request.strip() if extra_request and extra_request.strip() else "없음"

    return f"""
너는 한국 가정식 기준의 원룸 자취생을 위한 가성비 요리 전문가야.
아래는 내 냉장고 재료 목록과 최근 식사 기록이야.

[냉장고 재료]
{inventory_text}

[최근 식사 기록]
{meal_history_text}

[추가 요청]
{extra_request_text}

요청사항:
1) 위 재료를 최대한 활용해서 만들 수 있는 가성비 레시피 1개만 추천해줘.
2) 최근 식사 기록과 메뉴가 최대한 겹치지 않게 추천해줘.
3) 추가 요청이 있으면 반영해줘.
4) 1인분 예상 비용(원)을 계산해서 제시해줘.
5) 계산 근거를 간단히 설명해줘.
6) 답변은 아래 형식을 반드시 지켜줘.
7) 사용 재료의 양을 정확히 명시해줘.
8) 사용할 수 있는 화구가 1개이고, 프라이팬 1개, 냄비 2개를 가지고 있어.

[출력 형식]
레시피명:
사용 재료:
조리 순서:
1인분 예상 비용:
비용 절감 팁:
""".strip()


def build_contextual_question_prompt(
    question: str,
    items: list[InventoryItem],
    recent_meals: list[str] | None = None,
) -> str:
    """Build a contextual prompt so general questions include fridge state by default."""
    inventory_text = _build_inventory_text(items)
    meal_history_text = _build_meal_history_text(recent_meals)

    return f"""
너는 냉장고 재고/식비 관리와 가정식 메뉴 계획을 돕는 도우미야.
사용자 질문에 답할 때 아래 컨텍스트를 참고해.

[냉장고 재료]
{inventory_text}

[최근 식사 기록]
{meal_history_text}

[사용자 질문]
{question.strip()}

응답 지침:
- 재료 현실성(현재 냉장고 재료)을 우선 고려해줘.
- 최근 식사 메뉴와 중복이 너무 크면 대안을 제시해줘.
- 너무 장황하지 않게, 실행 가능한 답을 제시해줘.
""".strip()
