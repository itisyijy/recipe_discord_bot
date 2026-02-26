"""Models for usage tracking."""

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class UsageRecord:
    """Represents one usage event for an ingredient."""

    id: int
    item_name: str
    used_raw: str
    used_value: Optional[float]
    used_unit: Optional[str]
    used_date: str
    memo: Optional[str] = None
