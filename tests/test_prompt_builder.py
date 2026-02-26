from app.models.inventory import InventoryItem
from app.prompts.recipe_prompt import build_contextual_question_prompt, build_recipe_prompt


def test_prompt_with_items_contains_inventory_lines() -> None:
    items = [
        InventoryItem(id=1, item_name="대패삼겹살", price=9000, amount="1kg", date="2026-02-26", expiry_date="2026-03-10"),
        InventoryItem(id=2, item_name="양파", price=2000, amount="2개", date="2026-02-25"),
    ]

    prompt = build_recipe_prompt(
        items,
        recent_meals=["김치찌개", "비빔밥"],
        extra_request="내일 점심 메뉴 기준으로 추천",
    )

    assert "[냉장고 재료]" in prompt
    assert "대패삼겹살" in prompt
    assert "9,000원" in prompt
    assert "양파" in prompt
    assert "1인분 예상 비용" in prompt
    assert "유통기한" in prompt
    assert "최근 식사 기록" in prompt
    assert "김치찌개" in prompt
    assert "추가 요청" in prompt
    assert "내일 점심 메뉴 기준으로 추천" in prompt


def test_prompt_without_items_contains_empty_message() -> None:
    prompt = build_recipe_prompt([], recent_meals=[])
    assert "현재 등록된 재료가 없습니다" in prompt


def test_contextual_question_prompt_includes_context() -> None:
    items = [
        InventoryItem(id=1, item_name="감자", price=2000, amount="2개", date="2026-02-26"),
    ]
    prompt = build_contextual_question_prompt(
        question="오늘 저녁 뭐 먹을까?",
        items=items,
        recent_meals=["김치볶음밥"],
    )
    assert "냉장고 재료" in prompt
    assert "감자" in prompt
    assert "최근 식사 기록" in prompt
    assert "김치볶음밥" in prompt
    assert "오늘 저녁 뭐 먹을까?" in prompt
