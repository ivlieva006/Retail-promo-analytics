import pandas as pd


def analyze(df):
    weekly = (df.loc[df['sales_volume'] > 0]
              .groupby(['store_id', 'period_id'], as_index=False)['sales_volume'].sum()
              .sort_values(['store_id', 'period_id']))
    weekly['start_flag'] = weekly.groupby('store_id')['period_id'].diff().ne(1).astype(int)
    weekly['promo_seq'] = weekly.groupby('store_id')['start_flag'].cumsum()
    periods = (weekly.groupby(['store_id', 'promo_seq'], as_index=False)
               .agg(weeks=('period_id', 'nunique'), total_sales=('sales_volume', 'sum')))
    counts = periods.groupby('store_id').size()
    metrics = {'total_promo_periods': len(periods),
               'median_duration': periods['weeks'].median(),
               'median_promo_per_store': counts.median()}
    return periods, metrics
