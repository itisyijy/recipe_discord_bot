from app.models.inventory import InventoryItem
from app.services.recommendation_service import RecommendationService


def test_generate_recipe_without_api_key_returns_fallback() -> None:
    service = RecommendationService(api_key="", model_name="gemini-1.5-flash")
    items = [InventoryItem(id=1, item_name="대패삼겹살", price=9000, amount="1kg", date="2026-02-26")]

    result = service.generate_recipe(items)

    assert "GEMINI_API_KEY" in result


def test_generate_recipe_handles_gemini_error(monkeypatch) -> None:
    class BrokenModel:
        def generate_content(self, _prompt: str) -> None:
            raise RuntimeError("Gemini failure")

    monkeypatch.setattr(
        "app.services.recommendation_service.genai.GenerativeModel",
        lambda _model_name: BrokenModel(),
    )

    service = RecommendationService(api_key="dummy-key", model_name="gemini-1.5-flash")
    items = [InventoryItem(id=1, item_name="감자", price=2000, amount="2개", date="2026-02-26")]

    result = service.generate_recipe(items)

    assert "추천 생성에 실패" in result


def test_ask_general_without_api_key_returns_fallback() -> None:
    service = RecommendationService(api_key="", model_name="gemini-1.5-flash")
    result = service.ask_general("감자 요리 추천해줘")
    assert "GEMINI_API_KEY" in result


def test_ask_general_includes_context_prompt(monkeypatch) -> None:
    captured = {"prompt": ""}

    class FakeResponse:
        text = "ok"

    class FakeModel:
        def generate_content(self, prompt: str):
            captured["prompt"] = prompt
            return FakeResponse()

    monkeypatch.setattr(
        "app.services.recommendation_service.genai.GenerativeModel",
        lambda _model_name: FakeModel(),
    )

    service = RecommendationService(api_key="dummy-key", model_name="gemini-1.5-flash")
    items = [InventoryItem(id=1, item_name="감자", price=2000, amount="2개", date="2026-02-26")]
    result = service.ask_general("오늘 뭐 먹지?", items=items, recent_meals=["김치찌개"])

    assert result == "ok"
    assert "냉장고 재료" in captured["prompt"]
    assert "감자" in captured["prompt"]
    assert "김치찌개" in captured["prompt"]
