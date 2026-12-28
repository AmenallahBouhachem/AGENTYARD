import json
import sqlite3
from datetime import datetime

db = sqlite3.connect("shop.db")


def find_orders(customer_name):
    """All orders of a customer, newest first."""
    query = f"SELECT id, total, created FROM orders WHERE customer = '{customer_name}' ORDER BY created DESC"
    return db.execute(query).fetchall()


def add_order(customer_name, items, log=[]):
    """Save an order and return its number. `items` holds (name, price, quantity)."""
    total = 0
    for name, price, quantity in items:
        total += price * quantity
    cursor = db.execute(
        "INSERT INTO orders (customer, total, created) VALUES (?, ?, ?)",
        (customer_name, total, datetime.now().isoformat()),
    )
    log.append((customer_name, total))
    return cursor.lastrowid


def average_order(customer_name):
    """The average total of a customer's orders."""
    orders = find_orders(customer_name)
    return sum(total for _, total, _ in orders) / len(orders)


def load_settings(path):
    try:
        with open(path) as file:
            return json.load(file)
    except Exception:
        return {}
