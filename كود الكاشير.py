"""
Point of Sale (POS) System - Pure Python Implementation (Zero Frameworks)
Author: Raheeq Hasan Al-Shaer (220220852)
Courses: CSCI 2313 / WDMM 3314 - Islamic University of Gaza
"""

import sqlite3
from datetime import datetime
import uuid


class UserAccount:
    """Entity class representing an authenticated system user."""
    def __init__(self, user_id: str, username: str, password: str, role: str):
        self.user_id = user_id
        self.username = username
        self.password = password
        self.role = role


class Product:
    """Entity class representing a retail store product."""
    def __init__(self, barcode: str, title: str, price: float, stock_qty: int):
        self.barcode = barcode
        self.title = title
        self.price = price
        self.stock_qty = stock_qty

    def is_available(self, qty: int) -> bool:
        return qty > 0 and self.stock_qty >= qty


class POSDatabase:
    """DataAccess layer managing SQLite persistence without external ORMs."""
    def __init__(self, db_name: str = "pos_system.db"):
        self.conn = sqlite3.connect(db_name)
        self._create_tables()
        self._seed_initial_data()

    def _create_tables(self):
        cur = self.conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                role TEXT NOT NULL
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS products (
                barcode TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                price REAL NOT NULL,
                stock_qty INTEGER NOT NULL
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                transaction_id TEXT PRIMARY KEY,
                timestamp TEXT NOT NULL,
                cashier_id TEXT NOT NULL,
                total_amount REAL NOT NULL
            )
        """)
        self.conn.commit()

    def _seed_initial_data(self):
        cur = self.conn.cursor()
        cur.execute("INSERT OR IGNORE INTO users VALUES ('CASH01', 'cashier1', 'pos123', 'Cashier')")
        cur.execute("INSERT OR IGNORE INTO users VALUES ('MGR01', 'manager1', 'admin123', 'Store Manager')")
        cur.execute("INSERT OR IGNORE INTO products VALUES ('6291001', 'Wireless Mouse', 25.00, 15)")
        cur.execute("INSERT OR IGNORE INTO products VALUES ('6291002', 'Mechanical Keyboard', 45.00, 10)")
        cur.execute("INSERT OR IGNORE INTO products VALUES ('6291003', 'USB-C Hub', 30.00, 8)")
        self.conn.commit()


class POSCheckoutManager:
    """Control class orchestrating Use Case 1 (Login) and Use Case 2 (Checkout)."""
    TAX_RATE = 0.15

    def __init__(self, db: POSDatabase):
        self.db = db
        self.active_user = None
        self.cart = []

    # Use Case 1: Verify User (Login)
    def authenticate(self, username: str, password: str):
        cur = self.db.conn.cursor()
        cur.execute(
            "SELECT user_id, username, password, role FROM users WHERE username=? AND password=?",
            (username, password)
        )
        row = cur.fetchone()
        if row:
            self.active_user = UserAccount(*row)
            return True, f"Welcome {self.active_user.username} ({self.active_user.role})"
        return False, "Authentication Error: Invalid username or password."

    # Use Case 2: Process Sale Checkout - Scan & Add Item
    def add_to_cart(self, barcode: str, qty: int = 1):
        if not self.active_user:
            return False, "Access Denied: Please log in first."
        cur = self.db.conn.cursor()
        cur.execute("SELECT barcode, title, price, stock_qty FROM products WHERE barcode=?", (barcode,))
        row = cur.fetchone()
        if not row:
            return False, f"Error: Barcode '{barcode}' not found."
        product = Product(*row)
        in_cart = sum(i["qty"] for i in self.cart if i["product"].barcode == barcode)
        if qty <= 0 or not product.is_available(in_cart + qty):
            return False, f"Error: Insufficient stock for {product.title} (Available: {product.stock_qty - in_cart})."
        subtotal = round(product.price * qty, 2)
        self.cart.append({"product": product, "qty": qty, "subtotal": subtotal})
        return True, f"Added {qty} x {product.title} (${subtotal:.2f}) to cart."

    # Use Case 2: Process Sale Checkout - Finalize & Print Receipt
    def complete_checkout(self):
        if not self.active_user:
            return False, "Access Denied: Please log in first."
        if not self.cart:
            return False, "Warning: Shopping cart is empty."

        subtotal = sum(item["subtotal"] for item in self.cart)
        tax = round(subtotal * self.TAX_RATE, 2)
        grand_total = round(subtotal + tax, 2)
        tx_id = f"TX-{uuid.uuid4().hex[:8].upper()}"
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        cur = self.db.conn.cursor()
        for item in self.cart:
            prod = item["product"]
            cur.execute(
                "UPDATE products SET stock_qty = stock_qty - ? WHERE barcode = ?",
                (item["qty"], prod.barcode)
            )
        cur.execute(
            "INSERT INTO transactions VALUES (?, ?, ?, ?)",
            (tx_id, timestamp, self.active_user.user_id, grand_total)
        )
        self.db.conn.commit()

        receipt_lines = [
            "==========================================",
            "         ISLAMIC UNIVERSITY POS           ",
            f"Receipt ID : {tx_id}",
            f"Date/Time  : {timestamp}",
            f"Cashier    : {self.active_user.username}",
            "------------------------------------------",
        ]
        for item in self.cart:
            p = item["product"]
            receipt_lines.append(f"{p.title:<20} x{item['qty']}   ${item['subtotal']:>6.2f}")
        receipt_lines.extend([
            "------------------------------------------",
            f"Subtotal   : ${subtotal:>6.2f}",
            f"VAT (15%)  : ${tax:>6.2f}",
            f"TOTAL      : ${grand_total:>6.2f}",
            "=========================================="
        ])
        self.cart.clear()
        return True, "\n".join(receipt_lines)


if __name__ == "__main__":
    database = POSDatabase(":memory:")
    pos = POSCheckoutManager(database)
    ok, msg = pos.authenticate("cashier1", "pos123")
    print(msg)
    print(pos.add_to_cart("6291001", 2)[1])
    print(pos.add_to_cart("6291002", 1)[1])
    status, receipt = pos.complete_checkout()
    print(receipt)
