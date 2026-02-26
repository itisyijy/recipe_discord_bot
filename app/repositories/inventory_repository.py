"""Repository layer for inventory persistence."""

from typing import Optional

from app.db.connection import get_connection
from app.models.inventory import InventoryItem
from app.models.meal import MealRecord


class InventoryRepository:
    """Encapsulates SQLite CRUD for the inventory table."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path

    def add_item(
        self,
        item_name: str,
        price: int,
        amount: str,
        date: str,
        expiry_date: Optional[str],
        qty_value: Optional[float],
        qty_unit: Optional[str],
    ) -> int:
        """Insert an ingredient row and return its generated ID."""
        with get_connection(self.db_path) as conn:
            cursor = conn.execute(
                """
                INSERT INTO inventory (item_name, price, amount, date, expiry_date, qty_value, qty_unit)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (item_name, price, amount, date, expiry_date, qty_value, qty_unit),
            )
            conn.commit()
            return int(cursor.lastrowid)

    def list_items(self) -> list[InventoryItem]:
        """Return all inventory items ordered by newest purchase date then ID."""
        with get_connection(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT id, item_name, price, amount, date, expiry_date, qty_value, qty_unit
                FROM inventory
                ORDER BY date DESC, id DESC
                """
            ).fetchall()

        return [
            InventoryItem(
                id=int(row["id"]),
                item_name=str(row["item_name"]),
                price=int(row["price"]),
                amount=str(row["amount"]),
                date=str(row["date"]),
                expiry_date=str(row["expiry_date"]) if row["expiry_date"] else None,
                qty_value=float(row["qty_value"]) if row["qty_value"] is not None else None,
                qty_unit=str(row["qty_unit"]) if row["qty_unit"] else None,
            )
            for row in rows
        ]

    def get_item_by_id(self, item_id: int) -> Optional[InventoryItem]:
        """Return one inventory row by ID, or None if not found."""
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT id, item_name, price, amount, date, expiry_date, qty_value, qty_unit
                FROM inventory
                WHERE id = ?
                """,
                (item_id,),
            ).fetchone()

        if row is None:
            return None
        return InventoryItem(
            id=int(row["id"]),
            item_name=str(row["item_name"]),
            price=int(row["price"]),
            amount=str(row["amount"]),
            date=str(row["date"]),
            expiry_date=str(row["expiry_date"]) if row["expiry_date"] else None,
            qty_value=float(row["qty_value"]) if row["qty_value"] is not None else None,
            qty_unit=str(row["qty_unit"]) if row["qty_unit"] else None,
        )

    def delete_item_by_id(self, item_id: int) -> bool:
        """Delete one inventory row by ID and return whether a row was removed."""
        with get_connection(self.db_path) as conn:
            cursor = conn.execute("DELETE FROM inventory WHERE id = ?", (item_id,))
            conn.commit()
            return cursor.rowcount > 0

    def delete_expired_items(self, today_iso: str) -> int:
        """
        Delete inventory rows whose expiry_date is before today.

        Rows with NULL/blank/invalid expiry_date are not deleted.
        """
        with get_connection(self.db_path) as conn:
            cursor = conn.execute(
                """
                DELETE FROM inventory
                WHERE expiry_date IS NOT NULL
                  AND TRIM(expiry_date) != ''
                  AND DATE(expiry_date) IS NOT NULL
                  AND DATE(expiry_date) < DATE(?)
                """,
                (today_iso,),
            )
            conn.commit()
            return cursor.rowcount

    def item_exists(self, item_name: str) -> bool:
        """Return whether at least one inventory entry exists for item_name."""
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                "SELECT 1 FROM inventory WHERE item_name = ? LIMIT 1",
                (item_name,),
            ).fetchone()
        return row is not None

    def get_registered_units(self, item_name: str) -> set[str]:
        """Return known numeric units used for this ingredient."""
        with get_connection(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT DISTINCT qty_unit
                FROM inventory
                WHERE item_name = ? AND qty_unit IS NOT NULL
                """,
                (item_name,),
            ).fetchall()
        return {str(row["qty_unit"]) for row in rows if row["qty_unit"]}

    def sum_registered_quantity(self, item_name: str, qty_unit: str) -> float:
        """Sum all registered numeric quantity for an item in one unit."""
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT COALESCE(SUM(qty_value), 0) AS total
                FROM inventory
                WHERE item_name = ? AND qty_unit = ? AND qty_value IS NOT NULL
                """,
                (item_name, qty_unit),
            ).fetchone()
        return float(row["total"]) if row else 0.0

    def add_usage(
        self,
        item_name: str,
        used_raw: str,
        used_value: Optional[float],
        used_unit: Optional[str],
        used_date: str,
        memo: Optional[str],
    ) -> int:
        """Insert a usage record and return generated ID."""
        with get_connection(self.db_path) as conn:
            cursor = conn.execute(
                """
                INSERT INTO usage_log (item_name, used_raw, used_value, used_unit, used_date, memo)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (item_name, used_raw, used_value, used_unit, used_date, memo),
            )
            conn.commit()
            return int(cursor.lastrowid)

    def sum_used_quantity(self, item_name: str, used_unit: str) -> float:
        """Sum used numeric quantity for an item in one unit."""
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT COALESCE(SUM(used_value), 0) AS total
                FROM usage_log
                WHERE item_name = ? AND used_unit = ? AND used_value IS NOT NULL
                """,
                (item_name, used_unit),
            ).fetchone()
        return float(row["total"]) if row else 0.0

    def get_registered_totals(self) -> list[tuple[str, str, float]]:
        """Return aggregated registered totals by item and unit."""
        with get_connection(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT item_name, qty_unit, COALESCE(SUM(qty_value), 0) AS total
                FROM inventory
                WHERE qty_value IS NOT NULL AND qty_unit IS NOT NULL
                GROUP BY item_name, qty_unit
                """
            ).fetchall()
        return [(str(row["item_name"]), str(row["qty_unit"]), float(row["total"])) for row in rows]

    def get_used_totals(self) -> list[tuple[str, str, float]]:
        """Return aggregated used totals by item and unit."""
        with get_connection(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT item_name, used_unit, COALESCE(SUM(used_value), 0) AS total
                FROM usage_log
                WHERE used_value IS NOT NULL AND used_unit IS NOT NULL
                GROUP BY item_name, used_unit
                """
            ).fetchall()
        return [(str(row["item_name"]), str(row["used_unit"]), float(row["total"])) for row in rows]

    def add_meal(self, menu_name: str, eaten_date: str, memo: Optional[str]) -> int:
        """Insert meal history and return generated ID."""
        with get_connection(self.db_path) as conn:
            cursor = conn.execute(
                """
                INSERT INTO meal_log (menu_name, eaten_date, memo)
                VALUES (?, ?, ?)
                """,
                (menu_name, eaten_date, memo),
            )
            conn.commit()
            return int(cursor.lastrowid)

    def list_recent_meals(self, limit: int = 10) -> list[MealRecord]:
        """Return recent meal history ordered by date DESC then id DESC."""
        with get_connection(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT id, menu_name, eaten_date, memo
                FROM meal_log
                ORDER BY eaten_date DESC, id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

        return [
            MealRecord(
                id=int(row["id"]),
                menu_name=str(row["menu_name"]),
                eaten_date=str(row["eaten_date"]),
                memo=str(row["memo"]) if row["memo"] else None,
            )
            for row in rows
        ]
