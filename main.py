# Ивлиева Виктория Дмитриевна
from sqlalchemy import create_engine
from sqlalchemy import text
import pandas as pd

def create_temp_engine():
    """
    Create connection
    """
    
    engine = create_engine('postgresql://niq_test_user:niq_test_pwd@rc1d-9nhcng0zw57wke57.mdb.yandexcloud.net:6432/niq_test_db')   
        
    return engine

request = """
SELECT sales.*
FROM sales
JOIN store_chars ON sales.store_id = store_chars.store_id
JOIN store_types ON store_chars.store_type_id = store_types.type_id
WHERE store_types.type_name = 'supermarkets';
"""
engine = create_temp_engine()
with engine.connect() as con:
    df = pd.read_sql(text(request), con)
engine.dispose()

df.head(3)

#1
# df: store_id, period_id, sales_volume — только по супермаркетам
df = df[df['sales_volume'] > 0].drop_duplicates(['store_id','period_id'])
df = df.sort_values(['store_id','period_id'])

# начало нового промопериода, если разрыв по неделям
df['start_flag'] = df.groupby('store_id')['period_id'].diff().ne(1).astype(int)

# сквозная нумерация промопериодов внутри магазина
df['promo_seq'] = df.groupby('store_id')['start_flag'].cumsum()

# общее число промопериодов во всех магазинах
total_promo_periods = df[['store_id','promo_seq']].drop_duplicates().shape[0]


#2
# считаем длительность каждого промопериода
promo_duration = (
    df.groupby(['store_id', 'promo_seq'])['period_id']
      .nunique()                      # сколько уникальных недель в каждом отрезке
      .reset_index(name='weeks')
)

# медиана по всем промопериодам
median_duration = promo_duration['weeks'].median()

#3
# объём продаж по каждому промопериоду
sales_by_promo = (
    df.groupby(['store_id', 'promo_seq'])['sales_volume']
      .sum()
      .reset_index(name='total_sales')
)



#4
# считаем, сколько промопериодов у каждого магазина
promo_counts = (
    df.groupby('store_id')['promo_seq']
      .nunique()
      .reset_index(name='promo_count')
)

# медиана количества промопериодов на магазин
median_promo_per_store = promo_counts['promo_count'].median()
print("\nPandas/Python")
print("1) Общее количество промопериодов (во всех магазинах):", total_promo_periods)
print("2) Медиана продолжительности промопериода (в неделях):", median_duration)
print("3) Объём продаж по каждому промопериоду:\n", sales_by_promo.head())
print("4) Медиана количества промопериодов на один магазин:", median_promo_per_store)

with engine.connect() as con:

    # создаём временное представление "островов" (промопериодов)
    con.execute(text("""
        CREATE TEMP VIEW islands AS
        WITH agg AS (
          SELECT
            s.store_id,
            s.period_id,
            SUM(s.sales_volume) AS sales_volume
          FROM sales s
          JOIN store_chars sc ON s.store_id = sc.store_id
          JOIN store_types st ON sc.store_type_id = st.type_id
          WHERE st.type_name = 'supermarkets' AND s.sales_volume > 0
          GROUP BY s.store_id, s.period_id
        ),
        ordered AS (
          SELECT
            store_id,
            period_id,
            sales_volume,
            CASE
              WHEN LAG(period_id) OVER (PARTITION BY store_id ORDER BY period_id) = period_id - 1
                THEN 0 ELSE 1
            END AS start_flag
          FROM agg
        ),
        islands AS (
          SELECT
            store_id,
            period_id,
            sales_volume,
            SUM(start_flag) OVER (PARTITION BY store_id ORDER BY period_id) AS promo_seq
          FROM ordered
        )
        SELECT * FROM islands;
    """))

    # 1) Общее количество промопериодов
    total_promo_periods = pd.read_sql(text("""
        SELECT COUNT(*) AS total_promo_periods
        FROM (SELECT DISTINCT store_id, promo_seq FROM islands) t;
    """), con).iloc[0, 0]

    # 2) Медиана продолжительности промопериода (в неделях)
    median_duration = pd.read_sql(text("""
        WITH durations AS (
          SELECT store_id, promo_seq, COUNT(DISTINCT period_id) AS weeks
          FROM islands
          GROUP BY store_id, promo_seq
        )
        SELECT PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY weeks) AS median_weeks
        FROM durations;
    """), con).iloc[0, 0]

    # 3) Объём продаж по каждому промопериоду
    sales_by_promo = pd.read_sql(text("""
        SELECT
          store_id,
          promo_seq,
          ROUND(SUM(sales_volume)::numeric, 2) AS total_sales
        FROM islands
        GROUP BY store_id, promo_seq
        ORDER BY store_id, promo_seq;
    """), con)

    # 4) Медиана количества промопериодов на один магазин
    median_promo_per_store = pd.read_sql(text("""
        WITH per_store AS (
          SELECT store_id, COUNT(DISTINCT promo_seq) AS promo_count
          FROM islands
          GROUP BY store_id
        )
        SELECT PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY promo_count) AS median_promo_per_store
        FROM per_store;
    """), con).iloc[0, 0]


# Вывод результатов
print("\nSQL")
print("1) Общее количество промопериодов (во всех магазинах):", total_promo_periods)
print("2) Медиана продолжительности промопериода (в неделях):", median_duration)
print("3) Объём продаж по каждому промопериоду:\n", sales_by_promo.head())
print("4) Медиана количества промопериодов на один магазин:", median_promo_per_store)

engine.dispose()