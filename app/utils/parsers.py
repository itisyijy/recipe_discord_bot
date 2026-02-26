"""Input parsing helpers for bot commands."""

from datetime import date
import re
import shlex
from typing import Optional

REGISTER_USAGE = (
    '`!등록 [재료명] [가격] [수량] [유통기한(선택)]`\n'
    '예: `!등록 대패삼겹살 9000원 1kg 2026-03-05`'
)
USAGE_USAGE = '`!사용 [재료명] [사용량] [메모(선택)]`\n예: `!사용 대패삼겹살 200g 저녁요리`'
MEAL_LOG_USAGE = '`!식사기록 [메뉴명] [날짜(선택)]`\n예: `!식사기록 김치찌개 2026-02-26`'
_PRICE_PATTERN = re.compile(r"^\d[\d,]*원?$")
_QUANTITY_PATTERN = re.compile(r"^(\d+(?:\.\d+)?)([^\d]+)$")
_DATE_PATTERN = re.compile(r"^\d{4}[-/.]\d{1,2}[-/.]\d{1,2}$")


def parse_price(price_raw: str) -> int:
    """Normalize price text like '9,000원' into an integer KRW value."""
    cleaned = re.sub(r"\s+", "", price_raw.strip()).replace(",", "")
    if cleaned.endswith("원"):
        cleaned = cleaned[:-1]

    if not cleaned.isdigit():
        raise ValueError("가격은 숫자로 입력해야 합니다. 예: 9000원")

    price = int(cleaned)
    if price <= 0:
        raise ValueError("가격은 0보다 커야 합니다.")
    return price


def normalize_date(value: str) -> str:
    """Parse YYYY-MM-DD / YYYY/MM/DD / YYYY.MM.DD into ISO date text."""
    token = value.strip()
    if not _DATE_PATTERN.match(token):
        raise ValueError("날짜 형식은 YYYY-MM-DD 이어야 합니다. 예: 2026-03-05")
    token = token.replace("/", "-").replace(".", "-")
    year, month, day = token.split("-")
    parsed = date(int(year), int(month), int(day))
    return parsed.isoformat()


def parse_quantity(amount_raw: str) -> tuple[Optional[float], Optional[str]]:
    """
    Parse amount text like '1kg', '200 g', '3개' into numeric quantity.

    Returns (None, None) for non-numeric free-text values like '적당량'.
    """
    compact = re.sub(r"\s+", "", amount_raw.strip())
    if not compact:
        raise ValueError("수량을 입력해 주세요.")

    match = _QUANTITY_PATTERN.match(compact)
    if not match:
        return None, None

    qty_value = float(match.group(1))
    qty_unit = match.group(2).strip().lower()
    if qty_value <= 0:
        raise ValueError("수량은 0보다 커야 합니다.")
    if not qty_unit:
        raise ValueError("수량 단위를 입력해 주세요. 예: g, kg, 개")
    return qty_value, qty_unit


def parse_register_args(raw: str) -> tuple[str, int, str, Optional[str]]:
    """
    Parse registration arguments into (item_name, price, amount, expiry_date).

    Supported examples:
    - 대패삼겹살 9000원 1kg
    - 대패삼겹살 9000원 1kg 2026-03-05
    - "대패 삼겹살" "9,000원" "1 kg"
    - !등록 대패삼겹살 9000원 1kg
    """
    tokens = shlex.split(raw)
    if not tokens:
        raise ValueError(f"입력값이 비어 있습니다.\n{REGISTER_USAGE}")

    if tokens[0] in {"!등록", "등록"}:
        tokens = tokens[1:]

    if len(tokens) < 3:
        raise ValueError(f"입력 형식이 올바르지 않습니다.\n{REGISTER_USAGE}")

    price_index = None
    parsed_price = None

    # Find the most likely price token.
    for idx in range(1, len(tokens) - 1):
        candidate = tokens[idx]
        if not _PRICE_PATTERN.match(candidate.replace(" ", "")):
            continue
        try:
            parsed_price = parse_price(candidate)
            price_index = idx
            break
        except ValueError:
            continue

    if price_index is None or parsed_price is None:
        raise ValueError(f"가격을 찾을 수 없습니다.\n{REGISTER_USAGE}")

    item_name = " ".join(tokens[:price_index]).strip()
    suffix_tokens = tokens[price_index + 1 :]
    expiry_date: Optional[str] = None

    if len(suffix_tokens) >= 2:
        try:
            expiry_date = normalize_date(suffix_tokens[-1])
            suffix_tokens = suffix_tokens[:-1]
        except ValueError:
            expiry_date = None

    amount = " ".join(suffix_tokens).strip()

    if not item_name:
        raise ValueError(f"재료명을 입력해 주세요.\n{REGISTER_USAGE}")
    if not amount:
        raise ValueError(f"수량을 입력해 주세요.\n{REGISTER_USAGE}")

    return item_name, parsed_price, amount, expiry_date


def parse_usage_args(raw: str) -> tuple[str, str, float, str, Optional[str]]:
    """Parse usage command arguments into item, raw amount, numeric amount, unit, memo."""
    tokens = shlex.split(raw)
    if not tokens:
        raise ValueError(f"입력값이 비어 있습니다.\n{USAGE_USAGE}")

    if tokens[0] in {"!사용", "사용"}:
        tokens = tokens[1:]

    if len(tokens) < 2:
        raise ValueError(f"입력 형식이 올바르지 않습니다.\n{USAGE_USAGE}")

    qty_index = None
    qty_value: Optional[float] = None
    qty_unit: Optional[str] = None
    for idx in range(1, len(tokens)):
        maybe_value, maybe_unit = parse_quantity(tokens[idx])
        if maybe_value is not None and maybe_unit is not None:
            qty_index = idx
            qty_value = maybe_value
            qty_unit = maybe_unit
            break

    if qty_index is None or qty_value is None or qty_unit is None:
        raise ValueError(f"사용량은 숫자+단위로 입력해야 합니다. 예: 200g\n{USAGE_USAGE}")

    item_name = " ".join(tokens[:qty_index]).strip()
    memo = " ".join(tokens[qty_index + 1 :]).strip() or None
    if not item_name:
        raise ValueError(f"재료명을 입력해 주세요.\n{USAGE_USAGE}")

    return item_name, tokens[qty_index], qty_value, qty_unit, memo


def parse_meal_log_args(raw: str) -> tuple[str, Optional[str]]:
    """
    Parse meal log command arguments into (menu_name, eaten_date).

    Supported examples:
    - 김치찌개
    - 김치찌개 2026-02-26
    - !식사기록 "닭가슴살 샐러드" 2026-02-26
    """
    tokens = shlex.split(raw)
    if not tokens:
        raise ValueError(f"입력값이 비어 있습니다.\n{MEAL_LOG_USAGE}")

    if tokens[0] in {"!식사기록", "식사기록"}:
        tokens = tokens[1:]

    if not tokens:
        raise ValueError(f"메뉴명을 입력해 주세요.\n{MEAL_LOG_USAGE}")

    eaten_date: Optional[str] = None
    if len(tokens) >= 2:
        try:
            eaten_date = normalize_date(tokens[-1])
            tokens = tokens[:-1]
        except ValueError:
            eaten_date = None

    menu_name = " ".join(tokens).strip()
    if not menu_name:
        raise ValueError(f"메뉴명을 입력해 주세요.\n{MEAL_LOG_USAGE}")
    return menu_name, eaten_date
