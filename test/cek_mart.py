import os
import pandas as pd
from sqlalchemy import create_engine, text  # <-- PERBAIKAN 1: Impor fungsi 'text'
from dotenv import load_dotenv

# Load kredensial database
load_dotenv()
engine = create_engine(f"postgresql+psycopg2://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}")

# Kita tulis query SQL untuk mengambil sampel data dari Data Mart
query = """
    SELECT 
        bulan_analisis, 
        provinsi, 
        komoditas, 
        status_cuaca, 
        indeks_oni, 
        rata_rata_harga
    FROM mart_anomali_cuaca_oni
    WHERE komoditas LIKE '%%Cabai%%' OR komoditas LIKE '%%Beras%%'
    ORDER BY bulan_analisis, provinsi
    LIMIT 15;
"""

print("🔍 Mengambil data sampel dari mart_anomali_cuaca_oni...\n")

# Eksekusi query dan muat ke Pandas DataFrame
with engine.connect() as conn:
    # --- PERBAIKAN 2: Bungkus 'query' dengan fungsi 'text()' ---
    df = pd.read_sql(text(query), conn)

# Cetak hasilnya
print(df.to_string(index=False))