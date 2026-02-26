import pytest

from app.db.schema import initialize_database
from app.repositories.inventory_repository import InventoryRepository
from app.services.inventory_service import InventoryService


def _make_service(tmp_path) -> InventoryService:
    db_path = tmp_path / "inventory_service_test.db"
    initialize_database(str(db_path))
    repository = InventoryRepository(str(db_path))
    return InventoryService(repository)


def test_register_with_expiry_and_use_success(tmp_path) -> None:
    service = _make_service(tmp_path)
    created = service.register_item_from_raw("감자 3000원 3개 2026-03-10")
    assert created.expiry_date == "2026-03-10"

    result = service.use_item_from_raw("감자 2개")
    assert result.item_name == "감자"
    assert result.remaining_after == 1


def test_use_rejects_mixed_unit(tmp_path) -> None:
    service = _make_service(tmp_path)
    service.register_item_from_raw("대패삼겹살 9000원 1kg")
    with pytest.raises(ValueError):
        service.use_item_from_raw("대패삼겹살 200g")


def test_import_usage_csv(tmp_path) -> None:
    service = _make_service(tmp_path)
    service.register_item_from_raw("양파 2000원 3개")

    csv_text = "item_name,used_amount,used_date,memo\n양파,1개,2026-03-01,볶음\n양파,1개,,국"
    summary = service.import_usage_csv(csv_text)
    assert summary.success_count == 2
    assert summary.failure_count == 0


def test_delete_item_by_id(tmp_path) -> None:
    service = _make_service(tmp_path)
    created = service.register_item_from_raw("두부 2500원 1모")

    deleted = service.delete_item(created.id)
    assert deleted.id == created.id

    with pytest.raises(ValueError):
        service.delete_item(created.id)


def test_log_and_list_recent_meals(tmp_path) -> None:
    service = _make_service(tmp_path)
    first = service.log_meal("김치찌개", "2026-02-24", None)
    second = service.log_meal_from_raw("된장찌개 2026-02-25")
    assert first.id > 0
    assert second.id > first.id

    meals = service.get_recent_meals(limit=10)
    assert meals[0].menu_name == "된장찌개"
    assert meals[1].menu_name == "김치찌개"

    names = service.get_recent_meal_names(limit=2)
    assert names == ["된장찌개", "김치찌개"]
