import os
import json
import pandas as pd
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

# Load Kredensial Database
load_dotenv()
engine = create_engine(f"postgresql+psycopg2://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}")

# Lokasi file JSON di Bronze
script_dir = os.path.dirname(os.path.abspath(__file__))
bronze_dir = os.path.abspath(os.path.join(script_dir, "../../data/bronze"))

# Konfigurasi Pemetaan Dimensi: (Nama File JSON, Nama Tabel di DB)
dimensions = [
    ("dim_wilayah.json", "dim_wilayah"),
    ("dim_ump_2021_2026.json", "dim_ump"),
    ("dim_bbm.json", "dim_bbm"),
    ("dim_oni.json", "dim_oni")
]

def load_dimension_tables():
    print("Memulai proses pemuatan Tabel Dimensi (Enrichment Data)...")
    
    with engine.begin() as conn:
        for file_name, table_name in dimensions:
            file_path = os.path.join(bronze_dir, file_name)
            
            if not os.path.exists(file_path):
                print(f"⚠️ File tidak ditemukan: {file_name}. Melewati...")
                continue
                
            # Baca JSON
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            df = pd.DataFrame(data)
            
            # Ubah semua nama kolom menjadi huruf kecil (standar PostgreSQL)
            df.columns = [col.lower() for col in df.columns]
            
            # --- PERBAIKAN: Penyelarasan Nama Kolom ---
            # Jika ada kolom 'provid' (dari file dim_wilayah), ubah menjadi 'prov_id'
            if 'provid' in df.columns:
                df.rename(columns={'provid': 'prov_id'}, inplace=True)
            
            # TRUNCATE (Kosongkan tabel lama) agar tidak ada data ganda
            print(f"🧹 Mengosongkan tabel lama: {table_name}...")
            conn.execute(text(f"TRUNCATE TABLE {table_name};"))
            
            # INSERT data baru (append ke tabel yang baru dikosongkan)
            print(f"📥 Memasukkan {len(df)} baris ke tabel {table_name}...")
            df.to_sql(table_name, conn, if_exists='append', index=False)
            
            print(f"✅ Berhasil memuat {table_name}!\n")

    print("🎉 SEMUA TABEL DIMENSI BERHASIL DIMUAT KE DATA WAREHOUSE!")

if __name__ == "__main__":
    load_dimension_tables()