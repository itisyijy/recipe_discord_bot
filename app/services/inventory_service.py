"""Business logic for inventory operations."""

import csv
from dataclasses import dataclass
from datetime import date
from io import StringIO
from typing import Optional

from app.models.inventory import InventoryItem
from app.models.meal import MealRecord
from app.repositories.inventory_repository import InventoryRepository
from app.utils.parsers import (
    normalize_date,
    parse_meal_log_args,
    parse_price,
    parse_quantity,
    parse_register_args,
    parse_usage_args,
)


@dataclass(frozen=True)
class UsageResult:
    """Result of one successful usage registration."""

    usage_id: int
    item_name: str
    used_raw: str
    used_value: float
    used_unit: str
    used_date: str
    memo: Optional[str]
    remaining_after: float


@dataclass(frozen=True)
class UsageUploadSummary:
    """Batch upload result summary for CSV usage import."""

    success_count: int
    failure_count: int
    errors: list[str]


class InventoryService:
    """Coordinates parsing, validation, and persistence for inventory commands."""

    def __init__(self, repository: InventoryRepository) -> None:
        self.repository = repository

    def register_item_from_raw(self, raw_args: str) -> InventoryItem:
        """Parse user input, persist it, and return the created item."""
        item_name, price, amount, expiry_date = parse_register_args(raw_args)
        return self._register_item(item_name=item_name, price=price, amount=amount, expiry_date=expiry_date)

    def register_item(
        self,
        item_name: str,
        price_raw: str,
        amount: str,
        expiry_date_raw: Optional[str] = None,
    ) -> InventoryItem:
        """Register an item from explicit fields (for slash commands)."""
        item_name = item_name.strip()
        amount = amount.strip()
        if not item_name:
            raise ValueError("재료명을 입력해 주세요.")
        if not amount:
            raise ValueError("수량을 입력해 주세요.")

        price = parse_price(price_raw)
        expiry_date = normalize_date(expiry_date_raw) if expiry_date_raw else None
        return self._register_item(item_name=item_name, price=price, amount=amount, expiry_date=expiry_date)

    def _register_item(
        self,
        item_name: str,
        price: int,
        amount: str,
        expiry_date: Optional[str],
    ) -> InventoryItem:
        """Persist one inventory row after validation/parsing."""
        qty_value, qty_unit = parse_quantity(amount)
        today = date.today().isoformat()
        item_id = self.repository.add_item(
            item_name=item_name,
            price=price,
            amount=amount,
            date=today,
            expiry_date=expiry_date,
            qty_value=qty_value,
            qty_unit=qty_unit,
        )
        return InventoryItem(
            id=item_id,
            item_name=item_name,
            price=price,
            amount=amount,
            date=today,
            expiry_date=expiry_date,
            qty_value=qty_value,
            qty_unit=qty_unit,
        )

    def get_inventory(self) -> list[InventoryItem]:
        """Fetch all stored inventory items in display order."""
        return self.repository.list_items()

    def log_meal_from_raw(self, raw_args: str) -> MealRecord:
        """Parse meal log command input and persist one meal record."""
        menu_name, eaten_date = parse_meal_log_args(raw_args)
        return self.log_meal(menu_name=menu_name, eaten_date_raw=eaten_date, memo=None)

    def log_meal(
        self,
        menu_name: str,
        eaten_date_raw: Optional[str] = None,
        memo: Optional[str] = None,
    ) -> MealRecord:
        """Log one eaten menu entry."""
        menu_name = menu_name.strip()
        if not menu_name:
            raise ValueError("메뉴명을 입력해 주세요.")

        eaten_date = normalize_date(eaten_date_raw) if eaten_date_raw else date.today().isoformat()
        meal_id = self.repository.add_meal(menu_name=menu_name, eaten_date=eaten_date, memo=memo)
        return MealRecord(id=meal_id, menu_name=menu_name, eaten_date=eaten_date, memo=memo)

    def get_recent_meals(self, limit: int = 10) -> list[MealRecord]:
        """Return recent eaten meal records."""
        safe_limit = max(1, min(limit, 30))
        return self.repository.list_recent_meals(safe_limit)

    def get_recent_meal_names(self, limit: int = 10) -> list[str]:
        """Return recent eaten menu names only (for prompts/context)."""
        return [meal.menu_name for meal in self.get_recent_meals(limit=limit)]

    def delete_item(self, item_id: int) -> InventoryItem:
        """Delete one inventory row by ID and return the deleted record."""
        if item_id <= 0:
            raise ValueError("삭제 ID는 1 이상의 정수여야 합니다.")
        existing = self.repository.get_item_by_id(item_id)
        if existing is None:
            raise ValueError(f"ID {item_id} 항목을 찾을 수 없습니다.")
        deleted = self.repository.delete_item_by_id(item_id)
        if not deleted:
            raise ValueError(f"ID {item_id} 항목 삭제에 실패했습니다. 다시 시도해 주세요.")
        return existing

    def get_remaining_by_item(self) -> dict[str, str]:
        """
        Calculate remaining quantity text by ingredient.

        Rules:
        - same ingredient + same unit: auto subtraction supported
        - mixed units per ingredient: auto subtraction not supported
        """
        registered = self.repository.get_registered_totals()
        used_map = {(item_name, unit): total for item_name, unit, total in self.repository.get_used_totals()}

        per_item: dict[str, list[tuple[str, float]]] = {}
        for item_name, unit, total in registered:
            per_item.setdefault(item_name, []).append((unit, total))

        summary: dict[str, str] = {}
        for item_name, unit_totals in per_item.items():
            if len(unit_totals) > 1:
                summary[item_name] = "단위 혼합(자동계산 제외)"
                continue
            unit, total_registered = unit_totals[0]
            total_used = used_map.get((item_name, unit), 0.0)
            remaining = max(total_registered - total_used, 0.0)
            summary[item_name] = f"{self._format_quantity(remaining)}{unit}"
        return summary

    def use_item_from_raw(self, raw_args: str) -> UsageResult:
        """Parse !사용 command input and record usage with validation."""
        item_name, used_raw, _used_value, _used_unit, memo = parse_usage_args(raw_args)
        return self.record_usage(item_name=item_name, used_raw=used_raw, used_date=None, memo=memo)

    def use_item(
        self,
        item_name: str,
        used_raw: str,
        memo: Optional[str] = None,
        used_date: Optional[str] = None,
    ) -> UsageResult:
        """Record usage from explicit fields (for slash commands)."""
        item_name = item_name.strip()
        used_raw = used_raw.strip()
        if not item_name:
            raise ValueError("재료명을 입력해 주세요.")
        if not used_raw:
            raise ValueError("사용량을 입력해 주세요. 예: 200g")
        return self.record_usage(item_name=item_name, used_raw=used_raw, used_date=used_date, memo=memo)

    def record_usage(
        self,
        item_name: str,
        used_raw: str,
        used_date: Optional[str],
        memo: Optional[str],
    ) -> UsageResult:
        """Record usage and enforce same-unit subtraction rules."""
        if not self.repository.item_exists(item_name):
            raise ValueError(f"'{item_name}' 재료가 냉장고에 없습니다. 먼저 !등록으로 추가해 주세요.")

        used_value, used_unit = parse_quantity(used_raw)
        if used_value is None or used_unit is None:
            raise ValueError("사용량은 숫자+단위 형식으로 입력해 주세요. 예: 200g")

        registered_units = self.repository.get_registered_units(item_name)
        if not registered_units:
            raise ValueError(
                f"'{item_name}'은(는) 숫자형 수량으로 등록된 내역이 없어 자동 차감할 수 없습니다. "
                "예: 1kg, 500g, 3개 형식으로 등록해 주세요."
            )
        if len(registered_units) > 1:
            raise ValueError(
                f"'{item_name}'은(는) 여러 단위({', '.join(sorted(registered_units))})로 등록되어 자동 차감할 수 없습니다."
            )

        registered_unit = next(iter(registered_units))
        if used_unit != registered_unit:
            raise ValueError(
                f"단위가 다릅니다. '{item_name}' 등록 단위는 '{registered_unit}'이며, 사용량은 같은 단위로 입력해 주세요."
            )

        total_registered = self.repository.sum_registered_quantity(item_name, registered_unit)
        total_used = self.repository.sum_used_quantity(item_name, registered_unit)
        remaining_before = max(total_registered - total_used, 0.0)
        if used_value > remaining_before + 1e-9:
            raise ValueError(
                f"사용량이 현재 잔량을 초과합니다. 현재 추정 잔량: {self._format_quantity(remaining_before)}{registered_unit}"
            )

        normalized_date = normalize_date(used_date) if used_date else date.today().isoformat()
        usage_id = self.repository.add_usage(
            item_name=item_name,
            used_raw=used_raw,
            used_value=used_value,
            used_unit=used_unit,
            used_date=normalized_date,
            memo=memo,
        )
        remaining_after = max(remaining_before - used_value, 0.0)
        return UsageResult(
            usage_id=usage_id,
            item_name=item_name,
            used_raw=used_raw,
            used_value=used_value,
            used_unit=used_unit,
            used_date=normalized_date,
            memo=memo,
            remaining_after=remaining_after,
        )

    def import_usage_csv(self, csv_text: str) -> UsageUploadSummary:
        """
        Import usage rows from CSV text.

        Required columns:
        - item_name
        - used_amount

        Optional columns:
        - used_date (YYYY-MM-DD)
        - memo
        """
        reader = csv.DictReader(StringIO(csv_text))
        headers = set(reader.fieldnames or [])
        required = {"item_name", "used_amount"}
        if not required.issubset(headers):
            raise ValueError("CSV 헤더에 item_name, used_amount 컬럼이 필요합니다.")

        success_count = 0
        errors: list[str] = []
        for line_no, row in enumerate(reader, start=2):
            item_name = (row.get("item_name") or "").strip()
            used_amount = (row.get("used_amount") or "").strip()
            used_date = (row.get("used_date") or "").strip() or None
            memo = (row.get("memo") or "").strip() or None

            if not item_name or not used_amount:
                errors.append(f"{line_no}행: item_name/used_amount는 필수입니다.")
                continue

            try:
                self.record_usage(item_name=item_name, used_raw=used_amount, used_date=used_date, memo=memo)
                success_count += 1
            except ValueError as exc:
                errors.append(f"{line_no}행: {exc}")

        return UsageUploadSummary(
            success_count=success_count,
            failure_count=len(errors),
            errors=errors[:10],
        )

    @staticmethod
    def _format_quantity(value: float) -> str:
        if abs(value - round(value)) < 1e-9:
            return str(int(round(value)))
        return f"{value:.2f}".rstrip("0").rstrip(".")

    def format_quantity(self, value: float) -> str:
        """Public helper for consistent quantity rendering in cogs."""
        return self._format_quantity(value)
