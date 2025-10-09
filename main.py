# Ивлиева Виктория Дмитриевна 
from sqlalchemy import create_engine
from sqlalchemy import text
import pandas as pd

def create_temp_engine():
    engine = create_engine('postgresql://niq_test_user:niq_test_pwd@rc1d-9nhcng0zw57wke57.mdb.yandexcloud.net:6432/niq_test_db')    
    return engine

#Python и pandas
# 1 Загружаем все продажи супермаркетов
query = """
SELECT s.store_id, s.period_id, s.sales_volume
FROM sales s
JOIN store_chars sc ON s.store_id = sc.store_id
JOIN store_types st ON sc.store_type_id = st.type_id
WHERE st.type_name = 'supermarkets';
"""

engine = create_temp_engine()
df = pd.read_sql(text(query), con=engine)
engine.dispose()

# 2 Общее количество промопериодов
total_promo_periods = df['period_id'].nunique()

# 3 Объём продаж по каждому промопериоду
sales_by_period = df.groupby('period_id')['sales_volume'].sum().reset_index()

# 4 Количество промопериодов на один магазин
promo_counts = df.groupby('store_id')['period_id'].nunique().reset_index(name='promo_count')

# 5 Медиана количества промопериодов на магазин
median_promo_per_store = promo_counts['promo_count'].median()

# Вывод
print("Python и pandas")
print("1. Общее количество промопериодов:", total_promo_periods)
print("3. Объём продаж по каждому промопериоду:\n", sales_by_period.head())
print("4. Медиана количества промопериодов на один магазин:", median_promo_per_store)

#SQL
with engine.connect() as con:
    # 0️⃣ создаём временное представление (работает в рамках одного соединения)
    con.execute(text("""
        CREATE TEMP VIEW supermarket_sales AS
        SELECT s.store_id, s.period_id, s.sales_volume
        FROM sales s
        JOIN store_chars sc ON s.store_id = sc.store_id
        JOIN store_types st ON sc.store_type_id = st.type_id
        WHERE st.type_name = 'supermarkets';
    """))
    
    # 1 Общее количество промопериодов
    total_periods = pd.read_sql(text("""
        SELECT COUNT(DISTINCT period_id) AS total_promo_periods
        FROM supermarket_sales;
    """), con).iloc[0, 0]

    # 2 Объем продаж по каждому промопериоду
    sales_by_period = pd.read_sql(text("""
        SELECT period_id, SUM(sales_volume) AS total_sales
        FROM supermarket_sales
        GROUP BY period_id
        ORDER BY period_id;
    """), con)

    # 3 Медиана количества промопериодов на один магазин
    median_promo_per_store = pd.read_sql(text("""
        WITH promo_per_store AS (
            SELECT store_id, COUNT(DISTINCT period_id) AS promo_count
            FROM supermarket_sales
            GROUP BY store_id
        )
        SELECT PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY promo_count) AS median_promo_count
        FROM promo_per_store;
    """), con).iloc[0, 0]

print("\nSQL")
print(f"1. Общее количество промопериодов: {total_periods}")
print(f"3. Объём продаж по каждому промопериоду:\n{sales_by_period.head()}")
print(f"4. Медиана количества промопериодов на один магазин: {median_promo_per_store}")

engine.dispose()

# Можно добавить таблицу периодов с датами, нормализовать справочники и настроить связи,
#  чтобы база стала удобнее для аналитики и расчетов