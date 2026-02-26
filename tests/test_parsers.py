import pytest

from app.utils.parsers import parse_price, parse_quantity, parse_register_args, parse_usage_args
from app.utils.parsers import parse_meal_log_args


def test_parse_price_with_won_suffix() -> None:
    assert parse_price("9,000원") == 9000


def test_parse_price_plain_number() -> None:
    assert parse_price("6500") == 6500


def test_parse_register_args_basic() -> None:
    item_name, price, amount, expiry = parse_register_args("대패삼겹살 9000원 1kg")
    assert item_name == "대패삼겹살"
    assert price == 9000
    assert amount == "1kg"
    assert expiry is None


def test_parse_register_args_with_quotes_and_space() -> None:
    item_name, price, amount, expiry = parse_register_args('"대패 삼겹살" "9,000원" "1 kg"')
    assert item_name == "대패 삼겹살"
    assert price == 9000
    assert amount == "1 kg"
    assert expiry is None


def test_parse_register_args_with_expiry_date() -> None:
    item_name, price, amount, expiry = parse_register_args("대패삼겹살 9000원 1kg 2026-03-05")
    assert item_name == "대패삼겹살"
    assert price == 9000
    assert amount == "1kg"
    assert expiry == "2026-03-05"


def test_parse_register_args_invalid_format() -> None:
    with pytest.raises(ValueError):
        parse_register_args("대패삼겹살")


def test_parse_register_args_invalid_price() -> None:
    with pytest.raises(ValueError):
        parse_register_args("대패삼겹살 가격미정 1kg")


def test_parse_quantity_numeric() -> None:
    qty_value, qty_unit = parse_quantity("200 g")
    assert qty_value == 200
    assert qty_unit == "g"


def test_parse_quantity_free_text() -> None:
    qty_value, qty_unit = parse_quantity("적당량")
    assert qty_value is None
    assert qty_unit is None


def test_parse_usage_args_basic() -> None:
    item_name, used_raw, used_value, used_unit, memo = parse_usage_args("감자 2개 볶음요리")
    assert item_name == "감자"
    assert used_raw == "2개"
    assert used_value == 2
    assert used_unit == "개"
    assert memo == "볶음요리"


def test_parse_meal_log_args_basic() -> None:
    menu_name, eaten_date = parse_meal_log_args("김치찌개")
    assert menu_name == "김치찌개"
    assert eaten_date is None


def test_parse_meal_log_args_with_date() -> None:
    menu_name, eaten_date = parse_meal_log_args('"닭가슴살 샐러드" 2026-02-26')
    assert menu_name == "닭가슴살 샐러드"
    assert eaten_date == "2026-02-26"
