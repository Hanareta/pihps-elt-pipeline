import os
import sys
import time
import json
from datetime import timedelta, datetime
import pandas as pd
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
import requests
import pandera as pa
import re
import hashlib
import holidays


class PIHPSPipeline:
    def __init__(self):
        """Inisialisasi koneksi database saat Class dipanggil"""
        load_dotenv()
        
        self.engine = create_engine(
            f"postgresql+psycopg2://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}"
            f"@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}"
        )

    @retry(
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=2, min=2, max=60),
    retry=retry_if_exception_type((requests.exceptions.RequestException, requests.exceptions.Timeout)),
    reraise=True
    )
    def extract_from_api(self,start_date, end_date, price_type_id, province_id, tipe_laporan=1 ):
        """Fungsi spesifik untuk menarik 1 hari data dari API BI"""
        API_URL = os.getenv("PIHPS_API_URL", "https://www.bi.go.id/hargapangan/WebSite/TabelHarga/GetGridDataDaerah") 
        params = {
        "price_type_id": price_type_id,
        "comcat_id": "",
        "province_id": province_id,
        "regency_id": "",
        "market_id": "",
        "tipe_laporan": tipe_laporan,
        "start_date": start_date,
        "end_date": end_date,
        "_": int(datetime.now().timestamp() * 1000) # Mencegah respons ter-cache
        }
        
        headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": "https://www.bi.go.id/hargapangan/WebSite/TabelHarga/Daerah"
        }
        
        response = requests.get(API_URL, params=params, headers=headers, timeout=30)
        response.raise_for_status()
        
        try:
            response = response.json()
            raw_json = response["data"]
            return raw_json
            
        except json.JSONDecodeError:
        # API BI kadang mengembalikan halaman HTML jika sedang gangguan / WAF aktif
            raise requests.exceptions.RequestException(f"Respon bukan JSON (Mungkin diblokir): {response.text[:100]}")
            pass

    def transform_data(self, raw_json, prov_id, pt_id):
        """Fungsi untuk meratakan JSON dan membersihkan data dengan Pandas/Pandera"""
        df = pd.DataFrame(raw_json)

    #  Filter Level 2 (Mencegah Double Counting)
        if 'level' in df.columns:
            df = df[df['level'] == 2].copy()
        
        if 'name' in df.columns:
            df.rename(columns={'name': 'komoditas'}, inplace=True)

    # 3. Identifikasi Kolom secara Aman (Regex untuk format DD/MM/YYYY)
        id_vars = [col for col in df.columns if col in ['no', 'komoditas', 'level']]
        date_columns = [col for col in df.columns if re.match(r'\d{2}/\d{2}/\d{4}', col)]

    # 4. Flattening / Unpivoting
        df_melted = pd.melt(
            df, 
            id_vars=id_vars, 
            value_vars=date_columns, 
            var_name='tanggal', 
            value_name='harga'
    )

    # Standardisasi Tanggal & Injeksi Metadata
        df_melted['tanggal'] = pd.to_datetime(df_melted['tanggal'], format='%d/%m/%Y').dt.strftime('%Y-%m-%d')
        df_melted['province_id'] = prov_id
        df_melted['price_type_id'] = pt_id


        df_melted['is_holiday'] = False
        df_melted['is_imputed'] = False

    # Jika harga "-", biasanya menandakan hari libur/akhir pekan (tidak ada survei)
        id_holidays = holidays.Indonesia(years=df_melted['tanggal'].dt.year.unique())
        df_melted['is_holiday'] = df_melted['tanggal'].dt.date.isin(id_holidays)

        non_holiday_dash_mask = (df_melted['harga'] == '-') & (~df_melted['is_holiday'])
        df_melted.loc[non_holiday_dash_mask, 'is_imputed'] = True
    
    # Jika harga benar-benar kosong (indikasi gangguan tarikan API)
        imputed_mask = df_melted['harga'].isna() | (df_melted['harga'] == '')
        df_melted.loc[imputed_mask, 'is_imputed'] = True

    # Bersihkan koma dan ubah harga menjadi float, yang error/libur akan otomatis jadi NaN
        df_melted['harga'] = df_melted['harga'].astype(str).str.replace(',', '')
        df_melted['harga'] = pd.to_numeric(df_melted['harga'], errors='coerce')


    # Pembuatan Row Hash Vectorized
        unique_string = (
            df_melted['province_id'].astype(str) + "_" + 
            df_melted['price_type_id'].astype(str) + "_" + 
            df_melted['komoditas'] + "_" + 
            df_melted['tanggal']
        )
    # List comprehension hash jauh lebih cepat dibanding apply axis=1
        df_melted['row_hash'] = [hashlib.md5(val.encode('utf-8')).hexdigest() for val in unique_string]

    # 7. Penataan Kolom Akhir (Sesuai Skema Database)
        final_columns = ['row_hash', 'province_id', 'price_type_id', 'komoditas', 'tanggal', 'harga', 'is_holiday', 'is_imputed']
        df_final = df_melted[final_columns]

        return df_final

    def load_to_db(self, clean_df):
        """
        Memuat data ke PostgreSQL Supabase menggunakan teknik Idempotent Upsert.
        Memastikan tidak ada baris ganda berdasarkan kunci row_hash.
        """
        clean_df['tanggal'] = pd.to_datetime(clean_df['tanggal'])
        clean_df['harga'] = pd.to_numeric(clean_df['harga'], errors='coerce')
        
        temp_table = "temp_fact_harga_staging"
        
        # 1. Lempar DataFrame ke tabel sementara (Temp Table) di Supabase
        # Kita pakai if_exists='replace' agar tabel ini selalu baru setiap kali fungsi dipanggil
        clean_df.to_sql(
            name=temp_table,
            con=self.engine,
            if_exists='replace',
            index=False
        )

        # 2. Susun daftar nama kolom secara dinamis dari DataFrame
        columns = ", ".join(clean_df.columns)

        # 3. True Upsert: Timpa data lama jika ada pembaruan harga
        upsert_query = text(f"""
            INSERT INTO fact_harga_harian ({columns})
            SELECT {columns} FROM {temp_table}
            ON CONFLICT (row_hash) DO UPDATE 
            SET harga = EXCLUDED.harga,
                is_holiday = EXCLUDED.is_holiday,
                is_imputed = EXCLUDED.is_imputed;
        """)

        # 4. Eksekusi SQL secara Transaksional (Kunci dengan blok `begin`)
        with self.engine.begin() as conn:
            # Lakukan pemindahan data
            conn.execute(upsert_query)
            
            # Hapus (Drop) tabel sementara agar tidak menjadi sampah di database
            conn.execute(text(f"DROP TABLE {temp_table};"))

    def get_high_water_mark(self):
        """Mencari tanggal terakhir di database untuk Daily Load (Abaikan masa depan/null)"""
        # PERBAIKAN: Jangan hitung tanggal yang harganya NULL atau dari masa depan
        query = text("""
            SELECT MAX(tanggal) 
            FROM fact_harga_harian 
            WHERE harga IS NOT NULL 
            AND tanggal <= CURRENT_DATE;
        """)
        with self.engine.connect() as conn:
            result = conn.execute(query).scalar()
            return result

    def run_pipeline(self, start_date, end_date):
        """Fungsi utama untuk menjalankan loop dari tanggal X ke Y"""
        print(f"🚀 Memulai Pipeline dari {start_date} hingga {end_date}...")
        
        current_date = start_date
        while current_date <= end_date:
            tgl_str = current_date.strftime("%Y-%m-%d")
            print(f"🔄 Memproses tanggal: {tgl_str}...")
            
            try:
                # 1. Extract
                raw_data = self.extract_from_api(tgl_str)
                
                # 2. Transform
                clean_data = self.transform_data(raw_data, tgl_str)
                
                # 3. Load
                if clean_data is not None and not clean_data.empty:
                    self.load_to_db(clean_data)
                    print(f"✅ Sukses menyimpan data tanggal {tgl_str}")
                else:
                    print(f"⚠️ Tidak ada data untuk tanggal {tgl_str} (Libur/Kosong)")
                    
            except Exception as e:
                print(f"❌ Gagal memproses tanggal {tgl_str}: {e}")
                
            current_date += timedelta(days=1)
            time.sleep(2) # Jeda sopan santun ke API BI