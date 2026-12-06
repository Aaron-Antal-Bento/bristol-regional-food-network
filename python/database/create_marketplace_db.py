"""
Generate a mock SQLite database for an online food marketplace.

Usage:
    python create_marketplace_db.py

By default, creates bristol_regional_food_network_db.sqlite in the same directory
as this script. If that file already exists, it is replaced.
"""

import json
import sqlite3
from pathlib import Path


DATABASE_PATH = Path(__file__).with_name("bristol_regional_food_network_db.sqlite")


# name, description, quantity, price, category, unit
PRODUCTS = [
    # Meat & poultry
    ("British Beef Mince 500g", "Fresh British beef mince", 42, 5.49, "Meat", "500g"),
    ("Chicken Breast Fillets 1kg", "Skinless chicken breast fillets", 28, 8.99, "Meat", "1kg"),
    ("Pork Sausages 6 Pack", "Traditional pork sausages", 35, 3.75, "Meat", "6 pack"),
    ("Lamb Leg Steaks 400g", "Two boneless lamb leg steaks", 16, 7.25, "Meat", "400g"),
    ("Beef Sirloin Steak 250g", "Single British sirloin steak", 20, 6.95, "Meat", "250g"),
    ("Turkey Mince 500g", "Lean turkey mince", 24, 4.85, "Meat", "500g"),

    # Fish & seafood
    ("Atlantic Salmon Fillets 2 Pack", "Fresh salmon fillets", 22, 6.50, "Fish & Seafood", "2 pack"),
    ("Cod Loin 250g", "Boneless cod loin", 18, 5.95, "Fish & Seafood", "250g"),
    ("King Prawns 300g", "Raw peeled king prawns", 30, 4.75, "Fish & Seafood", "300g"),
    ("Smoked Mackerel 200g", "Oak-smoked mackerel fillets", 14, 3.40, "Fish & Seafood", "200g"),

    # Dairy & eggs
    ("Whole Milk 2L", "British whole milk", 65, 1.65, "Dairy & Eggs", "2L"),
    ("Semi-Skimmed Milk 2L", "British semi-skimmed milk", 72, 1.55, "Dairy & Eggs", "2L"),
    ("Mature Cheddar 400g", "Mature cheddar cheese", 38, 3.25, "Dairy & Eggs", "400g"),
    ("Greek Style Yoghurt 500g", "Natural Greek style yoghurt", 26, 2.10, "Dairy & Eggs", "500g"),
    ("Salted Butter 250g", "British salted butter", 31, 2.05, "Dairy & Eggs", "250g"),
    ("Free Range Eggs 12 Pack", "Large free-range eggs", 44, 3.10, "Dairy & Eggs", "12 pack"),

    # Fruit
    ("Braeburn Apples 6 Pack", "Crisp British apples", 50, 2.20, "Fruit", "6 pack"),
    ("Bananas 1kg", "Ripened bananas", 60, 1.35, "Fruit", "1kg"),
    ("Strawberries 400g", "Fresh strawberries", 25, 2.75, "Fruit", "400g"),
    ("Blueberries 150g", "Fresh blueberries", 19, 2.30, "Fruit", "150g"),
    ("Seedless Grapes 500g", "Sweet seedless grapes", 33, 2.60, "Fruit", "500g"),
    ("Conference Pears 4 Pack", "Ripe conference pears", 28, 1.95, "Fruit", "4 pack"),

    # Vegetables
    ("Carrots 1kg", "Washed British carrots", 70, 0.85, "Vegetables", "1kg"),
    ("Broccoli", "Fresh broccoli head", 32, 1.10, "Vegetables", "each"),
    ("Baby Spinach 200g", "Washed baby spinach", 24, 1.45, "Vegetables", "200g"),
    ("Red Onions 1kg", "Red onions", 40, 1.25, "Vegetables", "1kg"),
    ("Maris Piper Potatoes 2.5kg", "British Maris Piper potatoes", 36, 2.40, "Vegetables", "2.5kg"),
    ("Cherry Tomatoes 300g", "Sweet cherry tomatoes", 29, 1.65, "Vegetables", "300g"),
    ("Cucumber", "Fresh cucumber", 45, 0.75, "Vegetables", "each"),
    ("Mixed Peppers 3 Pack", "Red, yellow and green peppers", 27, 1.80, "Vegetables", "3 pack"),

    # Bakery
    ("Sourdough Loaf", "Hand-finished sourdough bread", 18, 3.20, "Bakery", "loaf"),
    ("Wholemeal Bread 800g", "Sliced wholemeal bread", 34, 1.50, "Bakery", "800g loaf"),
    ("Butter Croissants 4 Pack", "All-butter croissants", 21, 2.25, "Bakery", "4 pack"),
    ("Plain Bagels 5 Pack", "Plain bakery bagels", 25, 1.70, "Bakery", "5 pack"),

    # Pantry & grains
    ("Long Grain Rice 1kg", "Long grain white rice", 55, 1.80, "Pantry & Grains", "1kg"),
    ("Penne Pasta 500g", "Durum wheat penne pasta", 64, 0.95, "Pantry & Grains", "500g"),
    ("Rolled Oats 1kg", "Whole rolled oats", 39, 1.60, "Pantry & Grains", "1kg"),
    ("Chickpeas 400g Tin", "Chickpeas in water", 48, 0.85, "Pantry & Grains", "400g tin"),
    ("Red Lentils 500g", "Dried red split lentils", 30, 1.45, "Pantry & Grains", "500g"),

    # Frozen
    ("Frozen Garden Peas 900g", "Frozen garden peas", 41, 1.75, "Frozen", "900g"),
    ("Frozen Mixed Berries 500g", "Frozen berry mix", 23, 3.10, "Frozen", "500g"),
    ("Frozen Fish Fingers 10 Pack", "Breaded white fish fingers", 19, 2.85, "Frozen", "10 pack"),

    # Drinks
    ("Orange Juice 1L", "Smooth orange juice", 37, 1.90, "Drinks", "1L"),
    ("Sparkling Water 1L", "Natural sparkling water", 80, 0.65, "Drinks", "1L"),
    ("Oat Drink 1L", "Barista-style oat drink", 29, 1.75, "Drinks", "1L"),

    # Condiments & sauces
    ("Extra Virgin Olive Oil 500ml", "Cold-pressed olive oil", 22, 6.50, "Condiments & Sauces", "500ml"),
    ("Tomato Pasta Sauce 500g", "Tomato and basil pasta sauce", 31, 1.85, "Condiments & Sauces", "500g"),
    ("Smooth Peanut Butter 340g", "Smooth roasted peanut butter", 26, 2.40, "Condiments & Sauces", "340g"),

    # Plant-based
    ("Plant-Based Burger 2 Pack", "Plant-based burger patties", 17, 3.95, "Plant-Based", "2 pack"),
    ("Tofu 280g", "Firm tofu", 21, 2.00, "Plant-Based", "280g"),
    ("Vegan Grated Cheese 200g", "Dairy-free grated alternative", 15, 2.65, "Plant-Based", "200g"),
]

# name, description, location, email
PRODUCERS = [
    ("Avon Valley Farm", "Family-run farm producing meat and poultry",
     "Bath, Somerset", "hello@avonvalley.example"),
    ("Severn Fresh Fisheries", "Sustainably sourced fish and seafood",
     "Portishead, Somerset", "orders@severnfresh.example"),
    ("Mendip Dairy Co-operative", "Local dairy products and free-range eggs",
     "Cheddar, Somerset", "sales@mendipdairy.example"),
    ("Orchard Grove", "Seasonal fruit and vegetables",
     "Stoke Gifford, Bristol", "hello@orchardgrove.example"),
    ("Bristol Independent Foods", "Local bakery, pantry and plant-based goods",
     "Bristol", "orders@bristolindependent.example"),
]

PRODUCER_FULFILMENT_OPTIONS = {
    "Avon Valley Farm": ["standard", "express"],
    "Severn Fresh Fisheries": ["express", "collection"],
    "Mendip Dairy Co-operative": ["standard", "collection"],
    "Orchard Grove": ["standard", "express", "collection"],
    "Bristol Independent Foods": ["collection"],
}

PRODUCER_BY_CATEGORY = {
    "Meat": "Avon Valley Farm",
    "Fish & Seafood": "Severn Fresh Fisheries",
    "Dairy & Eggs": "Mendip Dairy Co-operative",
    "Fruit": "Orchard Grove",
    "Vegetables": "Orchard Grove",
    "Bakery": "Bristol Independent Foods",
    "Pantry & Grains": "Bristol Independent Foods",
    "Frozen": "Bristol Independent Foods",
    "Drinks": "Bristol Independent Foods",
    "Condiments & Sauces": "Bristol Independent Foods",
    "Plant-Based": "Bristol Independent Foods",
}


# Mock audit entries. These are illustrative records, not real financial data.
# Fields: reference, type, amount, currency, status, description, performed_by
FINANCIAL_AUDITS = [
    ("PAY-1001", "Payment", 24.85, "GBP", "Approved",
     "Customer payment recorded for a marketplace order", "finance.admin"),
    ("REF-1002", "Refund", 5.49, "GBP", "Approved",
     "Refund issued for an unavailable product", "finance.admin"),
    ("COM-1003", "Commission", 2.49, "GBP", "Approved",
     "Marketplace commission recorded for a completed order", "system"),
    ("ADJ-1004", "Stock Value Adjustment", -12.00, "GBP", "Approved",
     "Inventory valuation adjustment following a stock check", "inventory.manager"),
    ("PAY-1005", "Payment", 18.60, "GBP", "Pending",
     "Payment awaiting reconciliation", "finance.assistant"),
    ("REF-1006", "Refund", 3.20, "GBP", "Pending",
     "Refund request awaiting review", "customer.support"),
    ("COM-1007", "Commission", 1.86, "GBP", "Approved",
     "Marketplace commission recorded for a completed order", "system"),
]


def create_database(database_path: Path = DATABASE_PATH) -> None:
    """Create the database schema and insert the mock data."""
    database_path.parent.mkdir(parents=True, exist_ok=True)

    # Rebuild the database from scratch each time the script is run.
    if database_path.exists():
        database_path.unlink()

    with sqlite3.connect(database_path) as connection:
        connection.execute("PRAGMA foreign_keys = ON")

        connection.executescript("""
            CREATE TABLE categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE
            );

            CREATE TABLE producers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                description TEXT,
                location TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                fulfilment_options TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sku TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                description TEXT,
                quantity INTEGER NOT NULL DEFAULT 0
                    CHECK (quantity >= 0),
                reserved_quantity INTEGER NOT NULL DEFAULT 0
                    CHECK (
                        reserved_quantity >= 0
                        AND reserved_quantity <= quantity
                    ),
                price REAL NOT NULL CHECK (price >= 0),
                category_id INTEGER NOT NULL,
                producer_id INTEGER NOT NULL,
                unit TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1
                    CHECK (is_active IN (0, 1)),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (category_id) REFERENCES categories(id),
                FOREIGN KEY (producer_id) REFERENCES producers(id)
            );

            CREATE TABLE orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_reference TEXT NOT NULL UNIQUE,
                customer_details TEXT,
                status TEXT NOT NULL DEFAULT 'Created'
                    CHECK (status IN ('Created', 'Confirmed', 'Cancelled')),
                total REAL NOT NULL DEFAULT 0 CHECK (total >= 0),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE order_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL CHECK (quantity > 0),
                unit_price REAL NOT NULL CHECK (unit_price >= 0),
                producer_id INTEGER NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
                FOREIGN KEY (product_id) REFERENCES products(id),
                FOREIGN KEY (producer_id) REFERENCES producers(id)
            );

            CREATE TABLE payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                payment_reference TEXT NOT NULL UNIQUE,
                order_id INTEGER NOT NULL,
                amount REAL NOT NULL CHECK (amount >= 0),
                currency TEXT NOT NULL DEFAULT 'GBP',
                payment_method TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Pending'
                    CHECK (status IN ('Pending', 'Completed', 'Failed', 'Refunded')),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (order_id) REFERENCES orders(id)
            );

            CREATE TABLE financial_audits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                transaction_reference TEXT NOT NULL,
                audit_type TEXT NOT NULL,
                amount REAL NOT NULL,
                currency TEXT NOT NULL DEFAULT 'GBP',
                status TEXT NOT NULL
                    CHECK (status IN ('Pending', 'Approved', 'Rejected')),
                description TEXT,
                performed_by TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE INDEX idx_products_category
                ON products(category_id);
            CREATE INDEX idx_products_producer
                ON products(producer_id);
            CREATE INDEX idx_products_name
                ON products(name);
            CREATE INDEX idx_order_items_order
                ON order_items(order_id);
            CREATE INDEX idx_order_items_producer
                ON order_items(producer_id);
            CREATE INDEX idx_payments_order
                ON payments(order_id);
            CREATE INDEX idx_audits_reference
                ON financial_audits(transaction_reference);
            CREATE INDEX idx_audits_type
                ON financial_audits(audit_type);
            CREATE INDEX idx_audits_status
                ON financial_audits(status);

            CREATE VIEW available_products AS
            SELECT
                p.id,
                p.sku,
                p.name,
                p.description,
                p.quantity,
                p.reserved_quantity,
                (p.quantity - p.reserved_quantity) AS available_quantity,
                p.price,
                p.producer_id,
                c.name AS category,
                p.unit,
                p.is_active
            FROM products AS p
            JOIN categories AS c ON c.id = p.category_id;
        """)

        connection.executemany(
            """
            INSERT INTO producers (
                name, description, location, email, fulfilment_options
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (
                    *producer,
                    json.dumps(PRODUCER_FULFILMENT_OPTIONS[producer[0]]),
                )
                for producer in PRODUCERS
            ],
        )
        producer_ids = dict(connection.execute(
            "SELECT name, id FROM producers"
        ).fetchall())

        category_names = sorted({product[4] for product in PRODUCTS})
        connection.executemany(
            "INSERT INTO categories (name) VALUES (?)",
            [(name,) for name in category_names],
        )

        category_ids = dict(connection.execute(
            "SELECT name, id FROM categories"
        ).fetchall())

        product_rows = []
        for number, (name, description, quantity, price, category, unit) in enumerate(
            PRODUCTS, start=1
        ):
            product_rows.append((
                f"FOOD-{number:04d}",
                name,
                description,
                quantity,
                0,  # All products start with no reserved stock.
                price,
                category_ids[category],
                producer_ids[PRODUCER_BY_CATEGORY[category]],
                unit,
            ))

        connection.executemany("""
            INSERT INTO products (
                sku, name, description, quantity, reserved_quantity,
                price, category_id, producer_id, unit
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, product_rows)

        connection.executemany("""
            INSERT INTO financial_audits (
                transaction_reference, audit_type, amount, currency,
                status, description, performed_by
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, FINANCIAL_AUDITS)

        connection.commit()

        product_count = connection.execute(
            "SELECT COUNT(*) FROM products"
        ).fetchone()[0]
        category_count = connection.execute(
            "SELECT COUNT(*) FROM categories"
        ).fetchone()[0]
        audit_count = connection.execute(
            "SELECT COUNT(*) FROM financial_audits"
        ).fetchone()[0]
        producer_count = connection.execute(
            "SELECT COUNT(*) FROM producers"
        ).fetchone()[0]
        reserved_total = connection.execute(
            "SELECT COALESCE(SUM(reserved_quantity), 0) FROM products"
        ).fetchone()[0]

    print(f"Database created: {database_path.resolve()}")
    print(f"Categories: {category_count}")
    print(f"Producers: {producer_count}")
    print(f"Products: {product_count}")
    print(f"Financial audit records: {audit_count}")
    print(f"Total reserved quantity: {reserved_total}")


if __name__ == "__main__":
    create_database()
