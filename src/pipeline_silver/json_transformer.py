import os
import glob
import json
import pandas as pd
import hashlib
import re
import numpy as np

def process_pihps_json(file_path):

    # 1. Ekstraksi Metadata dari Nama File
    filename = os.path.basename(file_path)
    match = re.search(r'prov(\d+)_pt(\d+)', filename)
    if not match:
        return None
    
    prov_id = int(match.group(1))
    pt_id = int(match.group(2))

    with open(file_path, 'r', encoding='utf-8') as f:
        try:
            raw_json = json.load(f)
        except json.JSONDecodeError:
            return None
        
    if "data" not in raw_json or not raw_json["data"]:
        return None
        
    df = pd.DataFrame(raw_json["data"])

    # 2. Filter Level 2 (Mencegah Double Counting)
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
    holiday_mask = df_melted['harga'] == '-'
    df_melted.loc[holiday_mask, 'is_holiday'] = True
    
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

if __name__ == "__main__":
    print("Memulai proses transformasi data bronze ke silver")
    
    script_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.abspath(os.path.join(script_dir, "../.."))
    bronze_dir = os.path.join(project_root, "data", "bronze")
    silver_dir = os.path.join(project_root, "data", "silver")
    
    search_pattern = os.path.join(bronze_dir, "pihps_raw_*.json")
    bronze_files = glob.glob(search_pattern)
    
    if not bronze_files:
        print(f"❌ Error: Tidak ada file JSON ditemukan di:\n{bronze_dir}")
    else:
        print(f"✅ Ditemukan total {len(bronze_files):,} file mentah.")
        print("🚀 Memulai pemrosesan massal... (Mohon tunggu, ini akan memakan RAM dan CPU)")

        os.makedirs(silver_dir, exist_ok=True)
        all_dataframes = []
        
        for i, file in enumerate(bronze_files):
            df_processed = process_pihps_json(file)
            if df_processed is not None and not df_processed.empty:
                all_dataframes.append(df_processed)
            
            if (i + 1) % 1000 == 0:
                print(f"⏳ Sedang memproses... {i + 1:,} / {len(bronze_files):,} file")

        if all_dataframes:
            print(f"\n🔄 Menggabungkan {len(all_dataframes):,} tabel menjadi satu Data Warehouse raksasa...")
            final_silver_df = pd.concat(all_dataframes, ignore_index=True)
            
            # PENYIMPANAN PARQUET (Kunci agar tidak hang)
            output_path = os.path.join(silver_dir, "fact_harga_harian.parquet")
            
            print(f"💾 Menulis file Parquet (Super Kompresi) ke: {output_path}")
            final_silver_df.to_parquet(output_path, engine='pyarrow', index=False)
            
            print(f"\n🎉 SUKSES LUAR BIASA! Transformasi seluruh file selesai.")
            print(f"📈 Total Data yang Diselamatkan: {len(final_silver_df):,} baris data!")