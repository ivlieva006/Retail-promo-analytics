"""Create a reproducible synthetic dataset. Run only on a local demo database."""
import random
from sqlalchemy import text
from src.database import get_engine


def generate():
    rng = random.Random(42)
    stores = [{'store_id': i, 'store_type_id': 1 if i <= 80 else 2} for i in range(1, 101)]
    sales = []
    for store in stores:
        active = False
        for week in range(1, 105):
            active = rng.random() < (0.55 if active else 0.30)
            volume = rng.randint(10, 500) if active else 0
            sales.append(dict(store_id=store['store_id'], period_id=week, sales_volume=volume))
            if active and rng.random() < 0.15:
                sales.append(dict(store_id=store['store_id'], period_id=week, sales_volume=rng.randint(1, 100)))
    return stores, sales


def seed(engine):
    if engine.url.host not in ('127.0.0.1', 'localhost', '::1') or engine.url.database != 'retail_demo':
        raise ValueError('Seed is allowed only on the local retail_demo database.')
    stores, sales = generate()
    with engine.begin() as con:
        for query in [
            'CREATE TABLE IF NOT EXISTS store_types (type_id INTEGER PRIMARY KEY, type_name TEXT NOT NULL)',
            'CREATE TABLE IF NOT EXISTS store_chars (store_id INTEGER PRIMARY KEY, store_type_id INTEGER NOT NULL REFERENCES store_types(type_id))',
            'CREATE TABLE IF NOT EXISTS sales (store_id INTEGER NOT NULL REFERENCES store_chars(store_id), period_id INTEGER NOT NULL, sales_volume INTEGER NOT NULL)',
            'TRUNCATE sales, store_chars, store_types',
            "INSERT INTO store_types VALUES (1, 'supermarkets'), (2, 'convenience')",
        ]:
            con.execute(text(query))
        con.execute(text('INSERT INTO store_chars VALUES (:store_id, :store_type_id)'), stores)
        con.execute(text('INSERT INTO sales VALUES (:store_id, :period_id, :sales_volume)'), sales)
    print(f'Created {len(stores)} synthetic stores and {len(sales)} sales rows.')

if __name__ == '__main__':
    engine = get_engine()
    try:
        seed(engine)
    finally:
        engine.dispose()
