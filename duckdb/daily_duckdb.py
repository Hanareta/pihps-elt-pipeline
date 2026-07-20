import duckdb
import pandas as pd
from datetime import datetime
import os
import sys
from src.pipeline_silver.pihps_pipeline import PIHPSPipeline
import time

pipeline = PIHPSPipeline()
extract = pipeline.extract_from_api
transform = pipeline.transform_data

DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'duckdb', 'pihps_dwh.duckdb'))
conn = duckdb.connect(DB_PATH)

def get_latest_date():
    
    try:
        #cek data paling terakhir + data tidak kosong
        result = conn.execute("SELECT MAX(tanggal) FROM fact_harga_harian WHERE harga is not null").fetchone()[0]
        if result:
            return pd.to_datetime(result).date()
    except Exception as e:
        print(f"Tabel mungkin belum ada atau kosong: {e}")
        
    return datetime.date.today() - datetime.timedelta(days=7)

def extract_and_transform_daily():
    start_date = get_latest_date() + pd.Timedelta(days=1)
    end_date = datetime.now().date() - pd.Timedelta(days=1) 
    
    #pengecekan data terbaru
    if start_date > end_date:
        print(f'data sudah paling update')
        sys.exit(0)
        
    print(f"Memulai penarikan data dari {start_date} hingga {end_date}...")
    
    list_df = []
    
    for prov in range(1,35):
        for pt in range(1,6):
            print(f'Menarik data dari prov_id : {prov} untuk jenis pasar : {pt}')
            raw_data = extract(start_date=start_date, end_date=end_date, price_type_id=pt ,province_id=prov)
            if raw_data:
                data = transform(raw_data, prov, pt)
                
                if data is not None and not data.empty:
                    list_df.append(data)
            time.sleep(2)
    
    if list_df:
        df = pd.concat(list_df, ignore_index=True)
        print(f"total data yang berhasil dikumpulkan{len(df)}")
    return df

def upsert_to_duckdb(df_daily):
    
    if df_daily.empty:
        print("Tidak ada data baru untuk dimasukkan hari ini.")
        return
    
    conn.register('temp_daily', df_daily)
    kolom_df = ", ".join(df_daily.columns)
    try:
        # PERBAIKAN 3: Eksekusi secara terpisah agar sistem tidak mengabaikan perintah INSERT
        conn.execute("BEGIN TRANSACTION;")
        
        conn.execute("""
            DELETE FROM fact_harga_harian AS target
            USING temp_daily AS source
            WHERE target.tanggal = source.tanggal
                AND target.province_id = source.province_id
                AND target.price_type_id = source.price_type_id
                AND target.komoditas = source.komoditas;
        """)
        
        # Masukkan menggunakan nama kolom yang spesifik
        conn.execute(f"""
            INSERT INTO fact_harga_harian ({kolom_df})
            SELECT {kolom_df} FROM temp_daily;
        """)
        
        conn.execute("COMMIT;")
        print("✅ Upsert Harian Berhasil! Transaksi telah disimpan permanen ke disk.")
        
    except Exception as e:
        # Jika terjadi error saat Delete/Insert, batalkan dengan aman
        conn.execute("ROLLBACK;")
        print(f"❌ Terjadi kesalahan saat Upsert, data dikembalikan ke keadaan semula: {e}")
    
    print("upsert harian berhasil, database telah diperbarui")
    



if __name__ == "__main__":
    
    df = extract_and_transform_daily()
    
    upsert_to_duckdb(df)
    
    # raw = extract(start_date='2026-07-03', end_date='2026-07-04', price_type_id=1, province_id=1)
    # df = transform(raw, 1, 1)
    # print(df)
    # upsert_to_duckdb(df)
    
    # print(get_latest_date())
    
    # conn.execute("DELETE FROM fact_harga_harian WHERE tanggal = '2026-07-03'")