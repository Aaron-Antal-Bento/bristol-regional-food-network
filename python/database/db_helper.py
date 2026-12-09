from __future__ import annotations

import json
import os
import sqlite3
import uuid
from collections import defaultdict
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Generator, Iterable

from .create_marketplace_db import PRODUCER_FULFILMENT_OPTIONS

FULFILMENT_OPTION_LABELS = {
    "standard": "Standard Delivery",
    "express": "Express Delivery",
    "collection": "Collection",
}

DATABASE_PATH = Path(
    os.environ.get(
        "MARKETPLACE_DB_PATH",
        Path(__file__).with_name("bristol_regional_food_network_db.sqlite"),
    )
)

COMMISSION_RATE = 0.05  # 5% marketplace commission

ORDER_STATUSES = ("Created", "Confirmed", "Cancelled")
AUDIT_STATUSES = ("Pending", "Approved", "Rejected")


# --------------------------------------------------------------------------- #
# Errors
# --------------------------------------------------------------------------- #

class DatabaseHelperError(Exception):
    """Base class for helper errors."""


class ProductNotFoundError(DatabaseHelperError):
    pass


class InsufficientStockError(DatabaseHelperError):
    pass


class OrderNotFoundError(DatabaseHelperError):
    pass


# --------------------------------------------------------------------------- #
# Connection handling
# --------------------------------------------------------------------------- #
@contextmanager
def get_connection(
    database_path: Path | str | None = None,
) -> Generator[sqlite3.Connection, None, None]:
    """
    Open a connection, commit on success, roll back on error, always close.

    Usage:
        with get_connection() as conn:
            conn.execute(...)
    """
    path = Path(database_path) if database_path else DATABASE_PATH
    if not path.exists():
        raise FileNotFoundError(
            f"Database not found at {path}. Run create_marketplace_db.py first."
        )

    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _rows(cursor: sqlite3.Cursor) -> list[dict[str, Any]]:
    return [dict(row) for row in cursor.fetchall()]


def _round_money(value: float) -> float:
    return round(float(value) + 1e-9, 2)


def _normalise_items(items: Iterable[dict[str, Any]]) -> dict[int, int]:
    """
    Turn a list of {"id": ..., "quantity": ...} dicts into {product_id: quantity},
    merging duplicates and validating quantities.
    """
    totals: dict[int, int] = defaultdict(int)
    for item in items:
        try:
            product_id = int(item["id"])
            quantity = int(item["quantity"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"Each item needs an integer 'id' and 'quantity': {item!r}") from exc
        if quantity <= 0:
            raise ValueError(f"Quantity must be positive for product {product_id}: {quantity}")
        totals[product_id] += quantity
    return dict(totals)


# --------------------------------------------------------------------------- #
# Products / catalogue
# --------------------------------------------------------------------------- #

def get_product_catalogue(
    include_inactive: bool = False,
    *,
    search_query: str | None = None,
    search_categories: list[str] | None = None,
) -> list[dict[str, Any]]:
    """
    Return products matching the optional search query and categories.
    """
    clauses = [] if include_inactive else ["p.is_active = 1"]
    params: list[str] = []

    if search_query is not None:
        if not isinstance(search_query, str):
            raise ValueError("search_query must be a string.")
        search_query = search_query.strip()
        if search_query:
            clauses.append("(p.name LIKE ? OR p.description LIKE ? OR p.sku LIKE ?)")
            pattern = f"%{search_query}%"
            params.extend((pattern, pattern, pattern))

    if search_categories is not None:
        if not isinstance(search_categories, list):
            raise ValueError("search_categories must be a list of category names.")
        if any(
            not isinstance(category, str) or not category.strip()
            for category in search_categories
        ):
            raise ValueError("search_categories must contain non-empty category names.")
        categories = list(dict.fromkeys(
            category.strip() for category in search_categories
        ))
        if categories:
            placeholders = ",".join("?" for _ in categories)
            clauses.append(f"c.name IN ({placeholders})")
            params.extend(categories)

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = """
        SELECT
            p.id,
            p.sku,
            p.name,
            p.description,
            p.quantity,
            p.reserved_quantity AS reserved,
            (p.quantity - p.reserved_quantity) AS availableQuantity,
            p.price,
            p.producer_id AS producerId,
            pr.name AS producerName,
            c.name AS category,
            p.unit
        FROM products AS p
        JOIN categories AS c ON c.id = p.category_id
        JOIN producers AS pr ON pr.id = p.producer_id
        {where}
        ORDER BY c.name, p.name
    """
    with get_connection() as conn:
        return _rows(conn.execute(sql.format(where=where), params))


def get_products_by_ids(product_ids: Iterable[int]) -> dict[int, dict[str, Any]]:
    """Fetch products keyed by id. Missing ids are absent."""
    ids = list({int(i) for i in product_ids})
    if not ids:
        return {}
    placeholders = ",".join("?" for _ in ids)
    with get_connection() as conn:
        rows = conn.execute(
            f"SELECT * FROM available_products WHERE id IN ({placeholders})", ids
        ).fetchall()
    return {row["id"]: dict(row) for row in rows}


def _load_products_for_items(
    items: Iterable[dict[str, Any]],
) -> tuple[dict[int, int], dict[int, dict[str, Any]]]:
    wanted = _normalise_items(items)
    products = get_products_by_ids(wanted)
    missing = [product_id for product_id in wanted if product_id not in products]
    if missing:
        raise ProductNotFoundError(f"Products not found: {missing}")
    return wanted, products


def _get_priced_products(
    items: Iterable[dict[str, Any]],
) -> tuple[dict[int, int], dict[int, dict[str, Any]], float]:
    wanted, products = _load_products_for_items(items)
    total = _round_money(
        sum(products[product_id]["price"] * quantity for product_id, quantity in wanted.items())
    )
    return wanted, products, total


def _migrate_order_items_schema() -> None:
    with get_connection() as conn:
        columns = {
            row["name"] for row in conn.execute("PRAGMA table_info(order_items)")
        }
        if "producer_id" in columns and "supplier_id" not in columns:
            return
        if not columns:
            raise sqlite3.OperationalError("The order_items table does not exist.")

        producer_column = (
            "oi.producer_id" if "producer_id" in columns else "p.producer_id"
        )
        unresolved_items = conn.execute(
            f"""
            SELECT COUNT(*)
            FROM order_items AS oi
            LEFT JOIN products AS p ON p.id = oi.product_id
            WHERE p.id IS NULL OR {producer_column} IS NULL
            """
        ).fetchone()[0]
        if unresolved_items:
            raise ValueError(
                "Cannot migrate order_items: some items do not have a valid product "
                "and producer."
            )

        original_item_count = conn.execute(
            "SELECT COUNT(*) FROM order_items"
        ).fetchone()[0]
        conn.execute(
            """
            CREATE TABLE order_items_migrated (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL CHECK (quantity > 0),
                unit_price REAL NOT NULL CHECK (unit_price >= 0),
                producer_id INTEGER NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
                FOREIGN KEY (product_id) REFERENCES products(id),
                FOREIGN KEY (producer_id) REFERENCES producers(id)
            )
            """
        )
        conn.execute(
            f"""
            INSERT INTO order_items_migrated (
                id, order_id, product_id, quantity, unit_price, producer_id
            )
            SELECT
                oi.id, oi.order_id, oi.product_id, oi.quantity, oi.unit_price,
                {producer_column}
            FROM order_items AS oi
            JOIN products AS p ON p.id = oi.product_id
            """
        )
        migrated_item_count = conn.execute(
            "SELECT COUNT(*) FROM order_items_migrated"
        ).fetchone()[0]
        if migrated_item_count != original_item_count:
            raise ValueError(
                "Cannot migrate order_items without losing existing order items."
            )
        conn.execute("DROP TABLE order_items")
        conn.execute(
            "ALTER TABLE order_items_migrated RENAME TO order_items"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_order_items_order ON order_items(order_id)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_order_items_producer "
            "ON order_items(producer_id)"
        )


def get_categories() -> list[str]:
    with get_connection() as conn:
        return [row["name"] for row in conn.execute("SELECT name FROM categories ORDER BY name")]


# --------------------------------------------------------------------------- #
# Stock checks, reservations and inventory updates
# --------------------------------------------------------------------------- #

def check_stock_availability(items: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """
    Check requested quantities against *available* stock (quantity - reserved).

    items: [{"id": 1, "quantity": 2}, ...]

    Returns:
        {
          "available": bool,
          "shortages": [{"id", "name", "requested", "available"}, ...],
          "message": str,
        }
    """
    wanted = _normalise_items(items)
    products = get_products_by_ids(wanted)

    shortages = []
    for product_id, requested in wanted.items():
        product = products.get(product_id)
        if product is None or not product["is_active"]:
            shortages.append({
                "id": product_id,
                "name": product["name"] if product else None,
                "requested": requested,
                "available": 0,
            })
        elif requested > product["available_quantity"]:
            shortages.append({
                "id": product_id,
                "name": product["name"],
                "requested": requested,
                "available": product["available_quantity"],
            })

    if shortages:
        details = "; ".join(
            f"{s['name'] or 'Unknown product ' + str(s['id'])} "
            f"(requested {s['requested']}, available {s['available']})"
            for s in shortages
        )
        return {
            "available": False,
            "shortages": shortages,
            "message": f"Insufficient stock: {details}",
        }
    return {
        "available": True,
        "shortages": [],
        "message": "All requested quantities are available.",
    }


def reserve_stock(items: Iterable[dict[str, Any]]) -> None:
    """
    Reserve stock for every item, all-or-nothing.

    Raises InsufficientStockError (and changes nothing) if any item can't be
    reserved, including when another worker grabbed the stock first.
    """
    wanted = _normalise_items(items)
    with get_connection() as conn:
        for product_id, quantity in wanted.items():
            cursor = conn.execute(
                """
                UPDATE products
                SET reserved_quantity = reserved_quantity + ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                  AND is_active = 1
                  AND (quantity - reserved_quantity) >= ?
                """,
                (quantity, product_id, quantity),
            )
            if cursor.rowcount == 0:
                # Raising inside the context manager rolls back earlier items.
                raise InsufficientStockError(
                    f"Could not reserve {quantity} of product {product_id}: "
                    "not found, inactive or not enough available stock."
                )


def release_reserved_stock(items: Iterable[dict[str, Any]]) -> None:
    """
    Undo a reservation (e.g. payment failed or order cancelled).
    Never takes reserved_quantity below zero.
    """
    wanted = _normalise_items(items)
    with get_connection() as conn:
        for product_id, quantity in wanted.items():
            cursor = conn.execute(
                """
                UPDATE products
                SET reserved_quantity = reserved_quantity - ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND reserved_quantity >= ?
                """,
                (quantity, product_id, quantity),
            )
            if cursor.rowcount == 0:
                raise DatabaseHelperError(
                    f"Cannot release {quantity} of product {product_id}: "
                    "product missing or fewer units are reserved."
                )


def commit_reserved_stock(items: Iterable[dict[str, Any]]) -> None:
    """
    Turn a reservation into a real sale: reduce stock on hand and the reserved
    count by the same amount. Use after the order is confirmed / paid.
    """
    wanted = _normalise_items(items)
    with get_connection() as conn:
        for product_id, quantity in wanted.items():
            cursor = conn.execute(
                """
                UPDATE products
                SET quantity = quantity - ?,
                    reserved_quantity = reserved_quantity - ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND reserved_quantity >= ? AND quantity >= ?
                """,
                (quantity, quantity, product_id, quantity, quantity),
            )
            if cursor.rowcount == 0:
                raise DatabaseHelperError(
                    f"Cannot commit {quantity} of product {product_id}: "
                    "product missing or the stock was not reserved."
                )


# --------------------------------------------------------------------------- #
# Pricing and commission
# --------------------------------------------------------------------------- #

def calculate_commission(order_total: float, rate: float = COMMISSION_RATE) -> float:
    """Marketplace commission, rounded to pence."""
    return _round_money(float(order_total) * rate)


# --------------------------------------------------------------------------- #
# Producer assignment
# --------------------------------------------------------------------------- #

def _items_with_producers(items: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    wanted, products = _load_products_for_items(items)
    return [
        {
            "id": product_id,
            "quantity": quantity,
            "producerId": int(products[product_id]["producer_id"]),
        }
        for product_id, quantity in wanted.items()
    ]


def _migrate_producer_fulfilment_options() -> None:
    with get_connection() as conn:
        columns = {
            row["name"] for row in conn.execute("PRAGMA table_info(producers)")
        }
        if not columns:
            raise sqlite3.OperationalError("The producers table does not exist.")
        if "fulfilment_options" in columns:
            return

        conn.execute(
            "ALTER TABLE producers ADD COLUMN fulfilment_options "
            "TEXT NOT NULL DEFAULT '[]'"
        )
        conn.executemany(
            "UPDATE producers SET fulfilment_options = ? WHERE name = ?",
            [
                (json.dumps(options), producer_name)
                for producer_name, options in PRODUCER_FULFILMENT_OPTIONS.items()
            ],
        )


def _form_fulfilment_options(options_json: str) -> list[dict[str, str]]:
    options = json.loads(options_json)
    if not isinstance(options, list) or any(
        not isinstance(option, str) for option in options
    ):
        raise ValueError("Producer fulfilment options must be a JSON list of strings.")

    formatted_options = []
    for option in options:
        label = FULFILMENT_OPTION_LABELS.get(option)
        if label is None:
            raise ValueError(f"Unknown producer fulfilment option: {option!r}.")
        formatted_options.append({"label": label, "value": option})
    return formatted_options


def get_involved_producers(
    items: Iterable[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Return producer details and fulfilment options in first-seen order."""
    producer_ids = list(dict.fromkeys(
        item["producerId"] for item in _items_with_producers(items)
    ))
    if not producer_ids:
        return []

    _migrate_producer_fulfilment_options()
    placeholders = ",".join("?" for _ in producer_ids)
    with get_connection() as conn:
        producers = {
            row["id"]: dict(row)
            for row in conn.execute(
                f"""
                SELECT id, name, fulfilment_options
                FROM producers
                WHERE id IN ({placeholders})
                """,
                producer_ids,
            )
        }

    missing_producer_ids = [
        producer_id for producer_id in producer_ids if producer_id not in producers
    ]
    if missing_producer_ids:
        raise ProductNotFoundError(
            f"Producers not found for requested products: {missing_producer_ids}"
        )

    return [
        {
            "id": producer_id,
            "name": producers[producer_id]["name"],
            "fulfilmentOptions": _form_fulfilment_options(
                producers[producer_id]["fulfilment_options"]
            ),
        }
        for producer_id in producer_ids
    ]


def group_items_by_producer(
    items: Iterable[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Build producer orders with product details and calculated subtotals."""
    wanted, products = _load_products_for_items(items)
    grouped: dict[int, dict[str, Any]] = {}

    for product_id, quantity in wanted.items():
        product = products[product_id]
        producer_id = int(product["producer_id"])
        producer_order = grouped.setdefault(
            producer_id,
            {
                "producerId": producer_id,
                "producerTotal": 0.0,
                "products": [],
            },
        )
        producer_order["products"].append({
            "productId": product_id,
            "productName": product["name"],
            "price": product["price"],
            "quantity": quantity,
        })
        producer_order["producerTotal"] += product["price"] * quantity

    return [
        {
            **producer_order,
            "producerTotal": _round_money(producer_order["producerTotal"]),
        }
        for producer_order in grouped.values()
    ]


# --------------------------------------------------------------------------- #
# Orders
# --------------------------------------------------------------------------- #

def create_order(
    items: Iterable[dict[str, Any]],
    customer_details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Create an order with its line items, priced from the database.

    items: [{"id": 1, "quantity": 2}, ...]

    Returns {"orderId": int, "orderReference": "ORD-000001", "total": float}.
    """
    _migrate_order_items_schema()
    item_list = list(items)
    wanted, products, total = _get_priced_products(item_list)

    with get_connection() as conn:
        cursor = conn.execute(
            "INSERT INTO orders (order_reference, customer_details, total) VALUES (?, ?, ?)",
            (f"TMP-{uuid.uuid4().hex}", json.dumps(customer_details or {}), total),
        )
        order_id = cursor.lastrowid
        reference = f"ORD-{order_id:06d}"
        conn.execute("UPDATE orders SET order_reference = ? WHERE id = ?", (reference, order_id))

        conn.executemany(
            """
            INSERT INTO order_items (order_id, product_id, quantity, unit_price, producer_id)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (
                    order_id,
                    pid,
                    qty,
                    products[pid]["price"],
                    products[pid]["producer_id"],
                )
                for pid, qty in wanted.items()
            ],
        )

    return {"orderId": order_id, "orderReference": reference, "total": total}


def _resolve_order_id(conn: sqlite3.Connection, order: int | str) -> int:
    """Accept either the numeric id or the 'ORD-000001' reference."""
    if isinstance(order, int) or (isinstance(order, str) and order.isdigit()):
        row = conn.execute("SELECT id FROM orders WHERE id = ?", (int(order),)).fetchone()
    else:
        row = conn.execute("SELECT id FROM orders WHERE order_reference = ?", (order,)).fetchone()
    if row is None:
        raise OrderNotFoundError(f"Order {order!r} not found.")
    return row["id"]


def get_order(order: int | str) -> dict[str, Any]:
    """Order header plus its items. `order` is the id or the reference."""
    with get_connection() as conn:
        order_id = _resolve_order_id(conn, order)
        header = dict(conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone())
        header["customer_details"] = json.loads(header["customer_details"] or "{}")
        header["items"] = _rows(conn.execute(
            """
            SELECT
                oi.product_id AS id,
                p.name,
                oi.quantity,
                oi.unit_price,
                oi.producer_id AS producerId
            FROM order_items AS oi
            JOIN products AS p ON p.id = oi.product_id
            WHERE oi.order_id = ?
            """,
            (order_id,),
        ))
    return header


def get_order_items(order: int | str) -> list[dict[str, int]]:
    """Return line-item product ids and quantities for stock updates."""
    return [
        {"id": i["id"], "quantity": i["quantity"]}
        for i in get_order(order)["items"]
    ]


def set_order_status(order: int | str, status: str) -> None:
    """Set status to Created / Confirmed / Cancelled."""
    if status not in ORDER_STATUSES:
        raise ValueError(f"Status must be one of {ORDER_STATUSES}.")
    with get_connection() as conn:
        order_id = _resolve_order_id(conn, order)
        conn.execute(
            "UPDATE orders SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (status, order_id),
        )


def confirm_order(order: int | str) -> None:
    set_order_status(order, "Confirmed")


def cancel_order(order: int | str, release_stock: bool = True) -> None:
    """Cancel an order and (by default) release its reserved stock."""
    if release_stock:
        release_reserved_stock(get_order_items(order))
    set_order_status(order, "Cancelled")


# --------------------------------------------------------------------------- #
# Financial audits
# --------------------------------------------------------------------------- #

def _insert_financial_audit(
    conn: sqlite3.Connection,
    reference: str,
    audit_type: str,
    amount: float,
    status: str,
    description: str | None,
    performed_by: str,
    currency: str,
    producer_id: int | None,
) -> int:
    if status not in AUDIT_STATUSES:
        raise ValueError(f"Status must be one of {AUDIT_STATUSES}.")
    cursor = conn.execute(
        """
        INSERT INTO financial_audits (
            transaction_reference, audit_type, amount, currency,
            status, description, performed_by, producer_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            reference,
            audit_type,
            _round_money(amount),
            currency,
            status,
            description,
            performed_by,
            producer_id,
        ),
    )
    return cursor.lastrowid


def record_order_payment_audits(
    order_reference: str,
    order_total: float,
    performed_by: str = "system",
    status: str = "Approved",
    *,
    producer_id: int | None = None,
) -> dict[str, int]:
    """
    Convenience for the create-financial-audit worker: writes a Payment record
    and a Commission record for an order atomically. Returns both audit ids.
    """
    with get_connection() as conn:
        payment_id = _insert_financial_audit(
            conn,
            order_reference,
            "Payment",
            order_total,
            status,
            f"Customer payment recorded for order {order_reference}",
            performed_by,
            "GBP",
            producer_id,
        )
        commission_id = _insert_financial_audit(
            conn,
            order_reference,
            "Commission",
            calculate_commission(order_total),
            status,
            f"Marketplace commission recorded for order {order_reference}",
            performed_by,
            "GBP",
            producer_id,
        )
    return {"paymentAuditId": payment_id, "commissionAuditId": commission_id}