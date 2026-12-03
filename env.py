"""Environment: Text-to-SQL trên một DB SQLite nhỏ (cửa hàng).

Bốn phần của một environment:
  reset(seed)  -> make_db(seed)   : DB có cùng schema, dữ liệu khác nhau theo seed
  task         -> build_tasks()   : câu hỏi tiếng Việt + SQL tham chiếu (gold), sinh từ template + seed
  action       -> model viết đúng MỘT câu SELECT
  verify       -> verifier.verify : chạy SQL của model trên nhiều snapshot DB, so với gold

Chỉ dùng thư viện chuẩn (Python 3.9+).
"""
from __future__ import annotations

import random
import sqlite3

SCHEMA = """CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT, city TEXT, joined_year INTEGER);
CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT, category TEXT, price INTEGER);
CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER REFERENCES customers(id), product_id INTEGER REFERENCES products(id), qty INTEGER, order_month INTEGER, status TEXT);"""

CITIES = ["Hanoi", "Hue", "Danang", "Saigon", "Cantho"]
CATS = ["books", "toys", "tools", "food"]
STATUSES = ["paid", "cancelled", "pending"]
CUSTOMER_NAMES = ["An", "Binh", "Chi", "Dung", "Em", "Giang", "Ha", "Hung", "Khanh", "Lan", "Minh", "Nam", "Oanh", "Phuc"]
PRODUCT_NAMES = ["Atlas", "Bolt", "Cable", "Drill", "Eraser", "Flute", "Glue", "Hammer", "Ink", "Jam", "Kite", "Lamp", "Mug", "Nut"]

N_ORDERS = 40


def make_db(seed: int) -> sqlite3.Connection:
    """reset(seed): cùng schema, dữ liệu khác nhau theo seed. Cùng seed -> cùng DB."""
    r = random.Random(seed)
    conn = sqlite3.connect(":memory:")
    conn.executescript(SCHEMA)
    names = CUSTOMER_NAMES[:]
    r.shuffle(names)
    for i, n in enumerate(names, 1):
        conn.execute("INSERT INTO customers VALUES (?,?,?,?)", (i, n, r.choice(CITIES), r.randint(2018, 2023)))
    prices = r.sample(range(10, 200, 5), len(PRODUCT_NAMES))  # giá khác nhau từng sản phẩm -> top-N không hoà
    pnames = PRODUCT_NAMES[:]
    r.shuffle(pnames)
    for i, n in enumerate(pnames, 1):
        conn.execute("INSERT INTO products VALUES (?,?,?,?)", (i, n, CATS[(i - 1) % len(CATS)], prices[i - 1]))
    for i in range(1, N_ORDERS + 1):
        conn.execute(
            "INSERT INTO orders VALUES (?,?,?,?,?,?)",
            (i, r.randint(1, len(names)), r.randint(1, len(pnames)), r.randint(1, 5), r.randint(1, 12),
             r.choices(STATUSES, weights=[5, 2, 2])[0]),
        )
    conn.commit()
    return conn


PROMPT_TMPL = """Bạn là chuyên gia SQLite. Cho schema:

{schema}

Ghi chú: status chỉ nhận 'paid', 'cancelled' hoặc 'pending'; order_month từ 1 đến 12; doanh thu / chi tiêu của một đơn hàng = qty * price của sản phẩm trong đơn.

Câu hỏi: {question}

Chỉ trả về MỘT câu lệnh SELECT của SQLite trong khối ```sql ... ```, không giải thích."""


def make_prompt(task: dict) -> str:
    return PROMPT_TMPL.format(schema=SCHEMA, question=task["question"])


# ---------------------------------------------------------------- templates
# Mỗi template: rng -> (question, gold_sql, ordered). tier 1 = dễ ... 4 = khó.
JOIN_PO = "FROM orders o JOIN products p ON p.id = o.product_id"


def t1_count_status_month(r):
    s, m = r.choice(STATUSES), r.randint(2, 9)
    return (f"Có bao nhiêu đơn hàng có trạng thái '{s}' và order_month lớn hơn {m}?",
            f"SELECT COUNT(*) FROM orders WHERE status = '{s}' AND order_month > {m}", False)


def t1_products_cat_price(r):
    c, x = r.choice(CATS), r.randrange(20, 130, 10)
    return (f"Liệt kê tên các sản phẩm thuộc danh mục '{c}' có giá lớn hơn {x}.",
            f"SELECT name FROM products WHERE category = '{c}' AND price > {x}", False)


def t1_customers_city_year(r):
    c, y = r.choice(CITIES), r.randint(2018, 2022)
    return (f"Liệt kê tên các khách hàng ở thành phố '{c}' có joined_year từ {y} trở đi.",
            f"SELECT name FROM customers WHERE city = '{c}' AND joined_year >= {y}", False)


def t2_group_status(r):
    m = r.randint(3, 10)
    return (f"Với mỗi trạng thái đơn hàng, đếm số đơn có order_month nhỏ hơn hoặc bằng {m} (trả về status và số đơn; bỏ qua trạng thái không có đơn).",
            f"SELECT status, COUNT(*) FROM orders WHERE order_month <= {m} GROUP BY status", False)


def t2_group_city(r):
    y = r.randint(2018, 2022)
    return (f"Với mỗi thành phố có ít nhất một khách hàng có joined_year từ {y} trở đi, đếm số khách hàng đó (trả về city và số khách hàng).",
            f"SELECT city, COUNT(*) FROM customers WHERE joined_year >= {y} GROUP BY city", False)


def t2_top_products(r):
    c, n = r.choice(CATS), r.randint(2, 3)
    return (f"Cho biết tên {n} sản phẩm có giá cao nhất trong danh mục '{c}', sắp xếp từ giá cao xuống thấp.",
            f"SELECT name FROM products WHERE category = '{c}' ORDER BY price DESC LIMIT {n}", True)


def t3_revenue_cat_status(r):
    s, c = r.choice(STATUSES), r.choice(CATS)
    return (f"Tổng doanh thu của các đơn hàng có trạng thái '{s}' thuộc danh mục '{c}' là bao nhiêu?",
            f"SELECT SUM(o.qty * p.price) {JOIN_PO} WHERE o.status = '{s}' AND p.category = '{c}'", False)


def t3_customers_bought_cat(r):
    s, c = r.choice(STATUSES), r.choice(CATS)
    return (f"Liệt kê tên các khách hàng (mỗi tên một lần) đã có ít nhất một đơn hàng trạng thái '{s}' thuộc danh mục '{c}'.",
            f"SELECT DISTINCT c.name FROM customers c JOIN orders o ON o.customer_id = c.id JOIN products p ON p.id = o.product_id "
            f"WHERE o.status = '{s}' AND p.category = '{c}'", False)


def t3_qty_by_category(r):
    m = r.randint(3, 10)
    return (f"Với mỗi danh mục, tính tổng qty của các đơn hàng có order_month từ {m} trở đi (trả về category và tổng qty; bỏ qua danh mục không có đơn nào).",
            f"SELECT p.category, SUM(o.qty) {JOIN_PO} WHERE o.order_month >= {m} GROUP BY p.category", False)


def t4_big_spenders(r):
    x = r.randrange(300, 1300, 100)
    return (f"Liệt kê tên các khách hàng có tổng chi tiêu trên các đơn hàng 'paid' lớn hơn {x}.",
            f"SELECT c.name FROM customers c JOIN orders o ON o.customer_id = c.id JOIN products p ON p.id = o.product_id "
            f"WHERE o.status = 'paid' GROUP BY c.id, c.name HAVING SUM(o.qty * p.price) > {x}", False)


def t4_cat_min_orders(r):
    n = r.randint(3, 9)
    return (f"Liệt kê các danh mục (category) có ít nhất {n} đơn hàng trạng thái 'paid'.",
            f"SELECT p.category {JOIN_PO} WHERE o.status = 'paid' GROUP BY p.category HAVING COUNT(*) >= {n}", False)


def t4_never_ordered(r):
    s = r.choice(STATUSES)
    return (f"Liệt kê tên các sản phẩm chưa từng xuất hiện trong bất kỳ đơn hàng nào có trạng thái '{s}'.",
            f"SELECT name FROM products WHERE id NOT IN (SELECT product_id FROM orders WHERE status = '{s}')", False)


def t4_frequent_customers(r):
    n = r.randint(1, 3)
    return (f"Liệt kê tên các khách hàng có nhiều hơn {n} đơn hàng trạng thái 'paid'.",
            f"SELECT c.name FROM customers c JOIN orders o ON o.customer_id = c.id WHERE o.status = 'paid' "
            f"GROUP BY c.id, c.name HAVING COUNT(*) > {n}", False)


TEMPLATES = {
    1: [t1_count_status_month, t1_products_cat_price, t1_customers_city_year],
    2: [t2_group_status, t2_group_city, t2_top_products],
    3: [t3_revenue_cat_status, t3_customers_bought_cat, t3_qty_by_category],
    4: [t4_big_spenders, t4_cat_min_orders, t4_never_ordered, t4_frequent_customers],
}


def build_tasks(per_tier: int = 20, seed: int = 7) -> tuple[list, list]:
    """Sinh task theo template. Trả về (tasks, bị_loại).

    Task chỉ được giữ nếu: gold chạy được, kết quả không rỗng/NULL ở mọi snapshot,
    và kết quả KHÔNG giống hệt nhau ở mọi snapshot (nếu giống hệt thì một đáp án hằng số cũng PASS).
    """
    from verifier import gold_check  # import muộn để tránh vòng lặp

    r = random.Random(seed)
    tasks, dropped, seen = [], [], set()
    for tier, tmpls in TEMPLATES.items():
        got, tries = 0, 0
        while got < per_tier and tries < 2000:
            tries += 1
            tmpl = r.choice(tmpls)
            q, sql, ordered = tmpl(r)
            if q in seen:
                continue
            seen.add(q)
            idx = len(tasks) + len(dropped)
            task = {"id": f"t{tier}-{got:02d}", "tier": tier, "template": tmpl.__name__[3:], "question": q,
                    "gold_sql": sql, "ordered": ordered, "db_seed": 1000 + idx * 7}
            ok, why = gold_check(task)
            if ok:
                tasks.append(task)
                got += 1
            else:
                dropped.append({"id": task["id"], "question": q, "reason": why})
    return tasks, dropped


if __name__ == "__main__":
    ts, dr = build_tasks()
    print(f"{len(ts)} task giữ, {len(dr)} task loại (suy biến)")
    for t in ts[:3]:
        print(t["id"], t["question"], "->", t["gold_sql"])
