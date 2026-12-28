# Review of shop.py

**1. SQL injection in `find_orders` (serious).** The customer name is put into the query as text. A name such as `' OR '1'='1` returns the orders of all customers. Use a parameter:

```python
db.execute("SELECT id, total, created FROM orders WHERE customer = ? ORDER BY created DESC", (customer_name,))
```

**2. Orders are not saved in `add_order` (serious).** There is no `db.commit()`. The function returns an order number, but if the program stops or restarts, the order is gone. Put the insert into `with db:`, or call `db.commit()` after it.

**3. `average_order` fails for customers without orders.** `len(orders)` is 0, so a new customer causes a `ZeroDivisionError`. Return `None` or 0 if the list is empty.

**4. The default `log=[]` in `add_order` is shared.** Python creates this list only once, so it collects the names and totals of all customers and grows for as long as the program runs. Use `log=None` and create a new list inside, or remove it, because nothing reads it.

**5. `load_settings` hides every error.** A typing mistake in the file gives empty settings without any message, and the shop then runs with wrong values. Catch only `FileNotFoundError`, and let other errors through.

**Before it goes online,** 1 and 2 must be corrected. 3 will happen with the first new customer. 4 and 5 can follow soon after.
