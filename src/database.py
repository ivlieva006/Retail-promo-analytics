import os
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine

ROOT = Path(__file__).resolve().parents[1]

def get_engine():
    load_dotenv(ROOT / '.env')
    url = os.getenv('DATABASE_URL', 'postgresql+psycopg2://retail:retail_local@127.0.0.1:55432/retail_demo')
    return create_engine(url)
