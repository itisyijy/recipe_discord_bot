from app.db.schema import initialize_database
from app.repositories.inventory_repository import InventoryRepository


def test_add_and_list_items_with_sorting(tmp_path) -> None:
    db_path = tmp_path / "inventory_test.db"
    initialize_database(str(db_path))
    repository = InventoryRepository(str(db_path))

    id1 = repository.add_item("감자", 3000, "3개", "2026-02-20", None, 3, "개")
    id2 = repository.add_item("양파", 2000, "2개", "2026-02-21", "2026-03-03", 2, "개")
    id3 = repository.add_item("당근", 1500, "1개", "2026-02-21", None, 1, "개")

    assert id1 > 0
    assert id2 > id1
    assert id3 > id2

    items = repository.list_items()
    assert [item.id for item in items] == [id3, id2, id1]
    assert items[0].item_name == "당근"
    assert items[1].item_name == "양파"
    assert items[2].item_name == "감자"
    assert items[1].expiry_date == "2026-03-03"


def test_usage_aggregation(tmp_path) -> None:
    db_path = tmp_path / "inventory_test.db"
    initialize_database(str(db_path))
    repository = InventoryRepository(str(db_path))

    repository.add_item("대패삼겹살", 9000, "1kg", "2026-02-20", None, 1000, "g")
    repository.add_usage("대패삼겹살", "200g", 200, "g", "2026-02-21", None)
    repository.add_usage("대패삼겹살", "150g", 150, "g", "2026-02-22", "볶음")

    assert repository.item_exists("대패삼겹살") is True
    assert repository.get_registered_units("대패삼겹살") == {"g"}
    assert repository.sum_registered_quantity("대패삼겹살", "g") == 1000
    assert repository.sum_used_quantity("대패삼겹살", "g") == 350


def test_get_and_delete_item_by_id(tmp_path) -> None:
    db_path = tmp_path / "inventory_test.db"
    initialize_database(str(db_path))
    repository = InventoryRepository(str(db_path))

    item_id = repository.add_item("두부", 2500, "1모", "2026-02-23", None, 1, "모")
    item = repository.get_item_by_id(item_id)
    assert item is not None
    assert item.item_name == "두부"

    assert repository.delete_item_by_id(item_id) is True
    assert repository.get_item_by_id(item_id) is None
    assert repository.delete_item_by_id(item_id) is False


def test_add_and_list_recent_meals(tmp_path) -> None:
    db_path = tmp_path / "inventory_test.db"
    initialize_database(str(db_path))
    repository = InventoryRepository(str(db_path))

    id1 = repository.add_meal("김치찌개", "2026-02-25", None)
    id2 = repository.add_meal("된장찌개", "2026-02-26", "저녁")

    assert id1 > 0
    assert id2 > id1

    meals = repository.list_recent_meals(limit=10)
    assert [m.menu_name for m in meals] == ["된장찌개", "김치찌개"]
    assert meals[0].memo == "저녁"


def test_delete_expired_items_only_removes_past_date(tmp_path) -> None:
    db_path = tmp_path / "inventory_test.db"
    initialize_database(str(db_path))
    repository = InventoryRepository(str(db_path))

    past_id = repository.add_item("상한우유", 3000, "1팩", "2026-02-20", "2026-02-25", 1, "팩")
    today_id = repository.add_item("오늘우유", 3000, "1팩", "2026-02-20", "2026-02-26", 1, "팩")
    future_id = repository.add_item("내일우유", 3000, "1팩", "2026-02-20", "2026-02-27", 1, "팩")
    none_id = repository.add_item("무기한간장", 8000, "1병", "2026-02-20", None, 1, "병")

    deleted = repository.delete_expired_items("2026-02-26")
    assert deleted == 1

    assert repository.get_item_by_id(past_id) is None
    assert repository.get_item_by_id(today_id) is not None
    assert repository.get_item_by_id(future_id) is not None
    assert repository.get_item_by_id(none_id) is not None
