import duckdb
import os

lokasi_skrip = os.path.dirname(os.path.abspath(__file__))
db_name = os.path.join(lokasi_skrip, 'pihps_dwh.duckdb')
silver_data_path = 'D:/Coder/DWH_PIHPS/pihps-elt-pipeline/data/silver/fact_harga_harian.parquet'

def muat_data_ke_dwh(file):
    
    data_path = os.join(silver_data_path, file)
    print(f"Menghubungkan ke Data Lakehouse lokal: {db_name} ...")
    conn = duckdb.connect(db_name)
    
    
    query_upsert = f"""
    INSERT INTO fact_harga_harian 
    SELECT * FROM read_parquet('{data_path}') AS sumber
    WHERE sumber.row_hash NOT IN (
        SELECT row_hash FROM fact_harga_harian
    );
    """
    
    print(f"Memulai proses penarikan data dari {data_path}...")
    
    try:
        conn.execute(query_upsert)
        
        total_baris = conn.execute("SELECT COUNT(*) FROM fact_harga_harian").fetchone()[0]
        
        print("✅ SUKSES! Data berhasil dimuat (Ingested).")
        print(f"📊 Total baris di dalam tabel fact_harga_harian saat ini: {total_baris:,.0f} baris.")
        
    except Exception as e:
        print(f"⚠️ Gagal memuat data. Pastikan folder data/silver/ ada dan berisi file .parquet")
        print(f"Detail error: {e}")
        
    finally: 
        conn.close()
        
def load_dim_json(file_path, database, table):
    
    print(f'menghubungkan ke database {database}')
    conn = duckdb.connect(database)
    
    upsert_query = f"""
    INSERT INTO {table}
    SELECT * FROM read_json('{file_path}')
    """
    
    print(f'memulai penarikan data dari {file_path}')
    
    try:
        conn.execute(upsert_query)
        
        total_baris = conn.execute(f"SELECT count(*) FROM {table} ").fetchone()[0]
        
        print(f"total baris yang berhasil dimuat {total_baris:,.0f} baris")
    except Exception as e:
        print(f'Detail error: {e}')
    
    finally:
        conn.close()
    


if __name__ == "__main__":
    # Pastikan folder data/silver/ ada, jika belum buatkan foldernya (opsional)
    os.makedirs('data/silver', exist_ok=True)
    # muat_data_ke_dwh()
    path_dim_wilayah = 'D:/Coder/DWH_PIHPS/pihps-elt-pipeline/data/bronze/dim_wilayah.json'
    path_dim_ump = 'D:/Coder/DWH_PIHPS/pihps-elt-pipeline/data/bronze/dim_ump_2021_2026.json'
    path_dim_oni = 'D:/Coder/DWH_PIHPS/pihps-elt-pipeline/data/bronze/dim_oni.json'
    path_dim_bbm = 'D:/Coder/DWH_PIHPS/pihps-elt-pipeline/data/bronze/dim_bbm.json'
    
    # load_dim_json(path_dim_wilayah, db_name, 'dim_wilayah')
    # load_dim_json(path_dim_bbm, db_name, 'dim_bbm')
    load_dim_json(path_dim_oni, db_name, 'dim_oni')
    load_dim_json(path_dim_ump, db_name, 'dim_ump')