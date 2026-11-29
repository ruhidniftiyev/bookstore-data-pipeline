"""Bookstore CSV -> PostgreSQL. Run: python etl.py [--november]."""
import argparse
import csv
import os
import re
from collections import Counter
from datetime import datetime
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"

# Only spellings actually present in the supplied CSV files are normalized.
CITIES = {
    "baki": "Bakı", "bakı": "Bakı", "baku": "Bakı",
    "gence": "Gəncə", "gəncə": "Gəncə", "ganja": "Gəncə",
    "sumqayit": "Sumqayıt", "sumqayıt": "Sumqayıt", "sumgait": "Sumqayıt",
    "lenkeran": "Lənkəran", "lənkəran": "Lənkəran",
    "sheki": "Şəki", "şəki": "Şəki",
}
CATEGORIES = {
    "biznes": "Biznes", "tarix": "Tarix",
    "bədii": "Bədii ədəbiyyat", "bədii ədəbiyyat": "Bədii ədəbiyyat",
    "uşaq kitabları": "Uşaq kitabları", "usaq kitablari": "Uşaq kitabları",
    "it": "Texnologiya", "texnologiya": "Texnologiya",
}
STATUSES = {"completed", "cancelled", "refunded"}


def tidy(value):
    """Trim outer/extra spaces; allow empty CSV fields."""
    return " ".join((value or "").split())


def key(value):
    """Unicode-friendly comparison key (handles capital Azerbaijani İ)."""
    return tidy(value).casefold().replace("\u0307", "")


def parse_date(value):
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(tidy(value), fmt).date()
        except ValueError:
            pass
    raise ValueError("bad date")


def parse_time(value):
    value = tidy(value)
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return datetime.strptime(value, "%d.%m.%Y %H:%M")


def cents(value, optional=False):
    value = re.sub(r"\s*AZN\s*$", "", tidy(value), flags=re.I)
    value = value.replace(" ", "").replace(",", ".")
    if optional and not value:
        return None
    amount = Decimal(value)
    if not amount.is_finite() or amount < 0:
        raise ValueError("invalid price")
    return int((amount * 100).quantize(Decimal("1")))


def read_csv(filename):
    with (DATA / filename).open(encoding="utf-8-sig", newline="") as file:
        yield from csv.DictReader(file)


def customers():
    result, problems = {}, Counter()
    for row in read_csv("customers.csv"):
        cid = tidy(row["customer_id"])
        try:
            record = (
                cid, tidy(row["full_name"]).title(),
                CITIES[key(row["city"])], parse_date(row["signup_date"]),
                tidy(row["email"]).lower() or None,
            )
            if not cid or not record[1]:
                raise ValueError("missing required field")
        except (ValueError, KeyError):
            problems["invalid customer"] += 1
            continue
        if cid in result:
            problems["duplicate customer ID"] += 1
        result[cid] = record  # duplicates differ only in name capitalization
    return result, problems


def products():
    result, problems = {}, Counter()
    for row in read_csv("products.csv"):
        pid = tidy(row["product_id"])
        try:
            record = (pid, tidy(row["title"]),
                      CATEGORIES[key(row["category"])], cents(row["price"], optional=True))
            if not pid or not record[1]:
                raise ValueError("missing required field")
        except (ValueError, KeyError, ArithmeticError):
            problems["invalid product"] += 1
            continue
        if record[3] is None:
            problems["empty catalog price (kept as NULL)"] += 1
        result[pid] = record
    return result, problems


def orders(filename, valid_customers, valid_products, priority):
    result, problems = [], Counter()
    seen = set()
    for row in read_csv(filename):
        oid = tidy(row["order_id"])
        if oid in seen:
            problems["duplicate order ID"] += 1
            continue
        seen.add(oid)
        cid, pid = tidy(row["customer_id"]), tidy(row["product_id"])
        status = key(row["status"])
        reasons = []
        if not oid:
            reasons.append("missing order ID")
        if cid not in valid_customers:
            reasons.append("missing/unknown customer")
        if pid not in valid_products:
            reasons.append("unknown product")
        if status not in STATUSES:
            reasons.append("invalid status")
        try:
            timestamp = parse_time(row["order_ts"])
            quantity = int(tidy(row["quantity"]))
            price = cents(row["unit_price"])
            if quantity <= 0:
                reasons.append("nonpositive quantity")
        except (ValueError, ArithmeticError):
            reasons.append("invalid date, quantity or price")
        if reasons:
            problems["rejected orders"] += 1
            for reason in reasons:  # a single rejected order can have two causes
                problems[reason] += 1
            continue
        result.append((oid, timestamp, cid, pid, quantity, price, status, priority))
    return result, problems


def import_to_postgres(conn, people, books, base, november):
    """One transaction; rerunning it won't create duplicates or undo November updates."""
    conn.execute((ROOT / "schema.sql").read_text(encoding="utf-8"))
    with conn.cursor() as cur:
        cur.executemany(
            """INSERT INTO dim_customers VALUES (%s,%s,%s,%s,%s)
               ON CONFLICT(customer_id) DO UPDATE SET
               full_name=EXCLUDED.full_name, city=EXCLUDED.city,
               signup_date=EXCLUDED.signup_date, email=EXCLUDED.email""",
            people.values(),
        )
        cur.executemany(
            """INSERT INTO dim_products VALUES (%s,%s,%s,%s)
               ON CONFLICT(product_id) DO UPDATE SET
               title=EXCLUDED.title, category=EXCLUDED.category,
               list_price_cents=EXCLUDED.list_price_cents""",
            books.values(),
        )
        upsert = """INSERT INTO fact_orders VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                    ON CONFLICT(order_id) DO UPDATE SET
                    order_ts=EXCLUDED.order_ts, customer_id=EXCLUDED.customer_id,
                    product_id=EXCLUDED.product_id, quantity=EXCLUDED.quantity,
                    unit_price_cents=EXCLUDED.unit_price_cents,
                    status=EXCLUDED.status, source_priority=EXCLUDED.source_priority
                    WHERE EXCLUDED.source_priority >= fact_orders.source_priority"""
        cur.executemany(upsert, base)
        if november:
            cur.executemany(upsert, november)


def show_reports(conn):
    """Five assignment queries plus one simple data-quality assertion."""
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM fact_orders WHERE quantity <= 0 OR unit_price_cents < 0")
        assert cur.fetchone()[0] == 0, "Bad values passed the quality check"
        cur.execute("SELECT COUNT(*) FROM fact_orders")
        print(f"\nData quality: PASS | unique valid orders: {cur.fetchone()[0]}")
        for path in sorted((ROOT / "sql").glob("*.sql")):
            cur.execute(path.read_text(encoding="utf-8"))
            print(f"\n{path.stem}")
            print(" | ".join(column.name for column in cur.description))
            for record in cur.fetchall():
                print(" | ".join(str(value) for value in record))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--november", action="store_true", help="merge November changes (bonus)")
    args = parser.parse_args()
    people, p1 = customers()
    books, p2 = products()
    base, p3 = orders("orders_2026_08_10.csv", people, books, priority=0)
    november, p4 = (orders("orders_2026_11_01.csv", people, books, priority=1)
                    if args.november else ([], Counter()))

    print(f"Parsed: {len(people)} customers, {len(books)} books, "
          f"{len(base)} valid base rows, {len(november)} valid November rows")
    for name, count in (p1 + p2 + p3 + p4).items():
        print(f"  issue: {name}: {count}")

    import psycopg  # import here so parsing/unit tests also work without the DB driver
    dsn = os.environ.get("DATABASE_URL")
    if not dsn:
        raise SystemExit("DATABASE_URL not set: use docker compose up --build (see README)")
    with psycopg.connect(dsn) as conn:  # atomic commit on success, rollback on failure
        import_to_postgres(conn, people, books, base, november)
        show_reports(conn)


if __name__ == "__main__":
    main()
