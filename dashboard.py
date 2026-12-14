from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title='Retail Promo Analytics', layout='wide')
st.title('Retail Promo Analytics')
st.caption('Анализ продаж супермаркетов | Синтетические данные, не статистика NielsenIQ')
path = ROOT / 'results/promo_periods.csv'
if not path.exists():
    st.error('Нет результатов. Выполните python seed.py и python main.py, затем обновите страницу.')
    st.stop()
df = pd.read_csv(path)
if df.empty:
    st.warning('В результатах нет промопериодов.')
    st.stop()
st.sidebar.header('Фильтры')
stores = sorted(df.store_id.unique().tolist())
selected = st.sidebar.multiselect('Магазины (пусто — все)', stores)
lo, hi = int(df.weeks.min()), int(df.weeks.max())
range_weeks = st.sidebar.slider('Длительность, недель', lo, hi, (lo,hi)) if lo < hi else (lo,hi)
filtered = df[df.weeks.between(*range_weeks)]
if selected:
    filtered = filtered[filtered.store_id.isin(selected)]
if filtered.empty:
    st.warning('Нет данных для выбранных фильтров.')
    st.stop()
by_store = filtered.groupby('store_id', as_index=False).agg(periods=('promo_seq','size'), sales=('total_sales','sum'))
a,b,c,d = st.columns(4)
a.metric('Промопериоды', f'{len(filtered):,}'.replace(',', ' '))
b.metric('Медиана длительности', f'{filtered.weeks.median():g} нед.')
c.metric('Объем продаж', f'{filtered.total_sales.sum():,.0f}'.replace(',', ' '))
d.metric('Медиана периодов на магазин', f'{by_store.periods.median():g}')
st.caption('Метрики пересчитываются по фильтрам; медиана по магазинам с оставшимися периодами. Объем продаж — в единицах исходного датасета.')
left,right = st.columns(2)
duration = filtered.groupby('weeks',as_index=False).size().rename(columns={'size':'periods'})
with left:
    st.plotly_chart(px.bar(duration,x='weeks',y='periods',title='Распределение длительности',labels={'weeks':'Недели','periods':'Промопериоды'}),use_container_width=True)
with right:
    top = by_store.nlargest(10,'sales').sort_values('sales').assign(store=lambda x:x.store_id.astype(str))
    st.plotly_chart(px.bar(top,x='sales',y='store',orientation='h',title='Топ-10 магазинов по объему продаж',labels={'sales':'Объем продаж','store':'Магазин'}),use_container_width=True)
left,right = st.columns(2)
with left:
    st.plotly_chart(px.scatter(filtered,x='weeks',y='total_sales',hover_data=['store_id','promo_seq'],opacity=.5,title='Длительность и объем продаж',labels={'weeks':'Недели','total_sales':'Объем продаж'}),use_container_width=True)
with right:
    st.plotly_chart(px.histogram(by_store,x='periods',title='Количество периодов на магазин',labels={'periods':'Промопериоды','count':'Магазины'}),use_container_width=True)
st.subheader('Детализация промопериодов')
st.dataframe(filtered, use_container_width=True, hide_index=True)
st.download_button('Скачать выбранные данные CSV',filtered.to_csv(index=False).encode('utf-8-sig'),'filtered_periods.csv','text/csv')
st.caption('Промопериод в модели — последовательность недель с положительными продажами. Графики не доказывают эффект рекламных акций.')
