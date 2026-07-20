import duckdb
import os


def inisialisasi_dwh():
    lokasi_skrip = os.path.dirname(os.path.abspath(__file__))
    db_name = os.path.join(lokasi_skrip, 'pihps_dwh.duckdb')
    
    print(f"Memulai inisialisasi Data Lakehouse lokal : {db_name}")
    
    
    conn = duckdb.connect(db_name)
    
    query_fact_harga = """
    CREATE TABLE IF NOT EXISTS fact_harga_harian (
        row_hash VARCHAR,
        province_id INTEGER,
        price_type_id INTEGER,
        komoditas VARCHAR,
        tanggal DATE,
        harga NUMERIC,
        is_holiday BOOLEAN,
        is_imputed BOOLEAN
        
    );
    
    """
    
    query_dim_wilayah ="""
    CREATE TABLE IF NOT EXISTS dim_wilayah (
        province_id INTEGER PRIMARY KEY,
        provinsi VARCHAR,
        pulau VARCHAR
    )
    """
    
    query_dim_pasar ="""
    CREATE TABLE IF NOT EXISTS dim_pasar(
        price_type_id INTEGER PRIMARY KEY,
        pasar VARCHAR
    )
    """
    
    query_dim_bbm ="""
    CREATE TABLE IF NOT EXISTS dim_bbm(
        pulau VARCHAR,
        tanggal_berlaku DATE,
        jenis_bbm VARCHAR,
        harga NUMERIC
    )
    """
    query_dim_oni ="""
    CREATE TABLE IF NOT EXISTS dim_oni(
        periode DATE,
        indeks_oni INTEGER,
        kondisi VARCHAR
    )
    """
    
    query_dim_ump ="""
    CREATE TABLE IF NOT EXISTS dim_ump(
        provinsi VARCHAR,
        tahun DATE,
        ump NUMERIC
        
    )
    """
    
    
    print('Membuat tabel fact_harga_harian')
    conn.execute(query_fact_harga)
    print('fact_harga_harian berhasil dibuat')
    
    print("Membuat tabel dim_wilayah")
    conn.execute(query_dim_wilayah)
    print('dim_wilayah berhasil dibuat')
    
    print('Membuat tabel dim_pasar')
    conn.execute(query_dim_pasar)
    print('dim_pasar berhasil dibuat')
    
    print('Membuat tabel dim_bbm')
    conn.execute(query_dim_bbm)
    print('dim_bbm berhasil dbuat')
    
    print('Membuat tabel dim_oni')
    conn.execute(query_dim_oni)
    print('dim_oni berhasil dibuat')
    
    print('Membuat tabel dim_ump')
    conn.execute(query_dim_ump)
    print('dim_ump berhasil dibuat')
    conn.close()
    
if __name__ == "__main__":
    inisialisasi_dwh()
    
    
    
    