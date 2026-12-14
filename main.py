from pathlib import Path
import pandas as pd
from sqlalchemy import text
from src.database import get_engine
from src.analysis import analyze

ROOT = Path(__file__).resolve().parent
QUERY = '''SELECT s.store_id, s.period_id, s.sales_volume
FROM sales s
JOIN store_chars sc ON s.store_id = sc.store_id
JOIN store_types st ON sc.store_type_id = st.type_id
WHERE st.type_name = 'supermarkets' '''


def main():
    engine = get_engine()
    try:
        with engine.connect() as con:
            with con.begin():
                con.execute(text('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY'))
                raw = pd.read_sql(text(QUERY), con)
                query = (ROOT / 'sql/analysis.sql').read_text().strip().rstrip(';')
                sql = pd.read_sql(text(query), con)
                metrics_query = (ROOT / 'sql/metrics.sql').read_text().format(periods_query=query)
                sql_metrics = pd.read_sql(text(metrics_query), con).iloc[0].to_dict()
        python, metrics = analyze(raw)
        keys = ['store_id', 'promo_seq']
        pd.testing.assert_frame_equal(python.sort_values(keys).reset_index(drop=True),
                                      sql.sort_values(keys).reset_index(drop=True),
                                      check_dtype=False, check_exact=False, rtol=1e-8, atol=1e-8)
        pd.testing.assert_series_equal(pd.Series(metrics), pd.Series(sql_metrics), check_dtype=False)
        print('Python / SQL: результаты совпадают')
        print(pd.DataFrame({'Python': metrics, 'SQL': sql_metrics}).to_string())
        print('\nПродажи по промопериодам:\n', python.head().to_string(index=False))
        out = ROOT / 'results'
        out.mkdir(exist_ok=True)
        python.to_csv(out / 'promo_periods.csv', index=False)
        pd.DataFrame({'Python': metrics, 'SQL': sql_metrics}).to_csv(out / 'summary.csv')
    finally:
        engine.dispose()


if __name__ == '__main__':
    main()
