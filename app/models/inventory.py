"""Data models used by inventory-related features."""

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class InventoryItem:
    """Represents one stored ingredient record."""

    id: int
    item_name: str
    price: int
    amount: str
    date: str
    expiry_date: Optional[str] = None
    qty_value: Optional[float] = None
    qty_unit: Optional[str] = None
