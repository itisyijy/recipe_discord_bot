"""Models for eaten meal history."""

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class MealRecord:
    """Represents one eaten menu history record."""

    id: int
    menu_name: str
    eaten_date: str
    memo: Optional[str] = None
