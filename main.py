# Ивлиева Виктория Дмитриевна
import pandas as pd
from sqlalchemy import create_engine, text

# Подключение
DB_URL = "postgresql://niq_test_user:niq_test_pwd@rc1d-9nhcng0zw57wke57.mdb.yandexcloud.net:6432/niq_test_db"
engine = create_engine(DB_URL)


# Импорт данных 
request = """
SELECT s.store_id, s.period_id, s.sales_volume
FROM sales s
JOIN store_chars sc ON s.store_id = sc.store_id
JOIN store_types st ON sc.store_type_id = st.type_id
WHERE st.type_name = 'supermarkets';
"""
with engine.connect() as con:
    df = pd.read_sql(text(request), con)

# Обработка данных (Python/pandas) 
df = df.sort_values(["store_id", "period_id"]).copy()
df["sales_volume"] = pd.to_numeric(df["sales_volume"], errors="coerce").fillna(0)
df["prev_sales"] = df.groupby("store_id")["sales_volume"].shift(1).fillna(0)
df["start_flag"] = ((df["sales_volume"] > 0) & (df["prev_sales"] <= 0)).astype(int)
df["promo_seq"]  = df.groupby("store_id")["start_flag"].cumsum()
df_promos = df[df["sales_volume"] > 0].copy()

# 1 Общее количество промопериодов (во всех магазинах)
total_promo_periods_py = (
    df_promos[["store_id", "promo_seq"]]
    .drop_duplicates()
    .shape[0]
)

# 2 Медиана продолжительности промопериода (количество недель)
promo_lengths = (
    df_promos.groupby(["store_id", "promo_seq"], as_index=False)
    .size().rename(columns={"size": "weeks"})
)
median_promo_weeks_py = promo_lengths["weeks"].median() if not promo_lengths.empty else 0

# 3 Объем  продаж по каждому промопериоду
sales_by_promo_py = (
    df_promos.groupby(["store_id", "promo_seq"], as_index=False)
    .agg(
        start_period_id=("period_id", "min"),
        end_period_id=("period_id", "max"),
        total_sales=("sales_volume", "sum")
    )
)
sales_by_promo_py["total_sales"] = sales_by_promo_py["total_sales"].round(2)

# 4 Медиану количества промопериодов на один магазин
promo_counts = (
    df_promos[["store_id", "promo_seq"]]
    .drop_duplicates()
    .groupby("store_id", as_index=False)
    .size().rename(columns={"size": "promo_count"})
)
median_promos_per_store_py = promo_counts["promo_count"].median() if not promo_counts.empty else 0

#  Обработка данных (SQL) 
with engine.connect() as con:
    con.execute(text("""
        CREATE TEMP VIEW supermarket_sales AS
        SELECT s.store_id, s.period_id, COALESCE(s.sales_volume, 0)::numeric(18,4) AS sales_volume
        FROM sales s
        JOIN store_chars sc ON s.store_id = sc.store_id
        JOIN store_types st ON sc.store_type_id = st.type_id
        WHERE st.type_name = 'supermarkets';
    """))

    seq_cte = """
        WITH ordered AS (
          SELECT store_id, period_id, sales_volume,
                 LAG(sales_volume, 1, 0) OVER (PARTITION BY store_id ORDER BY period_id) AS prev_sales
          FROM supermarket_sales
        ),
        seq AS (
          SELECT store_id, period_id, sales_volume,
                 SUM(CASE WHEN sales_volume > 0 AND prev_sales <= 0 THEN 1 ELSE 0 END)
                 OVER (PARTITION BY store_id ORDER BY period_id
                       ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS promo_seq
          FROM ordered
        ),
        only_promos AS (
          SELECT store_id, period_id, sales_volume, promo_seq
          FROM seq
          WHERE sales_volume > 0
        )
    """

    total_promo_periods_sql = pd.read_sql(
        text(f"""{seq_cte}
                 SELECT COUNT(*) AS total_promo_periods
                 FROM (SELECT store_id, promo_seq FROM only_promos GROUP BY store_id, promo_seq) t;"""),
        con
    )["total_promo_periods"].iloc[0]

    medians_sql = pd.read_sql(
        text(f"""{seq_cte},
                promo_lengths AS (
                  SELECT store_id, promo_seq, COUNT(*)::numeric AS weeks
                  FROM only_promos
                  GROUP BY store_id, promo_seq
                ),
                promo_counts AS (
                  SELECT store_id, COUNT(DISTINCT promo_seq)::numeric AS promo_count
                  FROM only_promos
                  GROUP BY store_id
                )
                SELECT
                  COALESCE((SELECT PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY weeks) FROM promo_lengths), 0) AS median_promo_weeks,
                  COALESCE((SELECT PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY promo_count) FROM promo_counts), 0) AS median_promos_per_store;"""),
        con
    ).iloc[0].to_dict()

    sales_by_promo_sql = pd.read_sql(
        text(f"""{seq_cte}
                 SELECT store_id,
                        promo_seq,
                        MIN(period_id) AS start_period_id,
                        MAX(period_id) AS end_period_id,
                        SUM(sales_volume)::numeric(18,2) AS total_sales
                 FROM only_promos
                 GROUP BY store_id, promo_seq
                 ORDER BY store_id, promo_seq;"""),
        con
    )

engine.dispose()

# Вывод
print("1. Общее количество промопериодов (во всех магазинах):", int(total_promo_periods_py))

print("2. Медиана продолжительности промопериода (количество недель):", float(median_promo_weeks_py))

print("3. Объем продаж по каждому промопериоду:")
print(sales_by_promo_py.head().to_string(index=False))

print("4. Медиана количества промопериодов на один магазин:", float(median_promos_per_store_py))

print("\n---- SQL ----")
print("1. Общее количество промопериодов (во всех магазинах):", int(total_promo_periods_sql))

print("2. Медиана продолжительности промопериода (количество недель):", float(medians_sql["median_promo_weeks"]))

print("3. Объем продаж по каждому промопериоду:")
print(sales_by_promo_sql.head().to_string(index=False))

print("4. Медиана количества промопериодов на один магазин:", float(medians_sql["median_promos_per_store"]))

