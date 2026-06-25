import os
import pandas as pd
import pandera as pa
from sqlalchemy import create_engine, text
from dotenv import load_dotenv


load_dotenv()
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "postgres")


schema = pa.DataFrameSchema({
    "row_hash": pa.Column(str, nullable=False),
    "province_id": pa.Column(int, nullable=False),
    "price_type_id": pa.Column(int, nullable=False),
    "komoditas": pa.Column(str, nullable=False),
    "tanggal": pa.Column(pa.DateTime, nullable=False),
    "harga": pa.Column(float, nullable=True)
    })

def process_and_upsert():
    print("Memulai proses Validasi dan Upsert Ke Database...")
    
    script_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.abspath(os.path.join(script_dir, "../../"))
    silver_dir = os.path.join(project_root, "data", "silver")
    parquet_path = os.path.join(silver_dir, "fact_harga_harian.parquet")
    
    if not os.path.exists(parquet_path):
        print("❌ File Parquet tidak ditemukan!")
        return
    
    print("📦 Membaca file Parquet...")
    df = pd.read_parquet(parquet_path)
    df['tanggal'] = pd.to_datetime(df['tanggal'])
    
    print("🪓 Memisahkan data Hot Layer (2025-2026) dan Archive Layer (<2025)...")
    df_hot = df[df['tanggal'].dt.year >= 2025].copy()
    df_archive = df[df['tanggal'].dt.year < 2025].copy()
    
    print(f"📊 Hot Layer: {len(df_hot):,} baris siap dikirim ke Supabase.")
    print(f"🗄️ Archive Layer: {len(df_archive):,} baris akan disimpan secara lokal/Cloud Storage.")
    
    archive_path = os.path.join(silver_dir, "fact_harga_harian_archive_2021_2024.parquet")
    df_archive.to_parquet(archive_path, index=False)
    
    print("🔍 Menjalankan validasi kualitas data (Pandera)...")
    try:
        df_hot = schema.validate(df_hot)
        print("✅ Validasi Pandera SUKSES! Tidak ada anomali tipe data.")
    except pa.errors.SchemaError as err:
        print(f"❌ Validasi GAGAL pada kolom: {err.schema.name}")
        print(err)
        return
    
    engine = create_engine(f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}")
    
    print("🚀 Mengirim data ke Supabase (Menggunakan Tabel Sementara)...")
    
    temp_table_name = "temp_fact_harga"
    df_hot.to_sql(temp_table_name, engine, if_exists='replace', index=False, chunksize=50000, method='multi')
    
    
    upsert_query = f"""
    INSERT INTO fact_harga_harian (row_hash, province_id, price_type_id, komoditas, tanggal, harga, is_holiday, is_imputed)
    SELECT row_hash, province_id, price_type_id, komoditas, tanggal, harga, is_holiday, is_imputed
    FROM {temp_table_name}
    ON CONFLICT (row_hash) DO UPDATE SET
        harga = EXCLUDED.harga,
        is_holiday = EXCLUDED.is_holiday,
        is_imputed = EXCLUDED.is_imputed;
    """
    
    with engine.begin() as conn:
        print("🔄 Mengeksekusi instruksi ON CONFLICT DO UPDATE...")
        conn.execute(text(upsert_query))
        
        print("🧹 Membersihkan tabel sementara...")
        conn.execute(text(f"DROP TABLE {temp_table_name};"))
        
        print("🎉 BOOM! Seluruh data Hot Layer berhasil masuk ke Database dengan aman!")
    
if __name__ == "__main__":
    process_and_upsert()