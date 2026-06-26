from datetime import datetime, timedelta
import sys
import pandas as pd
from pihps_pipeline import PIHPSPipeline

def main():
    print("🤖 Menginisiasi Daily Incremental Load...")
    
    # 1. Panggil Class Pipeline yang Anda buat
    pipeline = PIHPSPipeline()
    
    # 2. Tanya database, tanggal berapa terakhir update?
    last_date = pipeline.get_high_water_mark()
    
    if last_date:
        start_date = last_date + timedelta(days=1)
    else:
        start_date = datetime.now().date() - timedelta(days=3)
        
    end_date = datetime.now().date() - timedelta(days=1)
    print(start_date, end_date)
    if start_date > end_date:
        print("✅ Data sudah 100% up-to-date! Tidak ada yang perlu ditarik.")
        sys.exit(0)
        
    # 3. Eksekusi!
    list_of_dataframes = [] # Gunakan List kosong sebagai penampung sementara
    
    print(f"🚀 Memulai penarikan data dari {start_date} hingga {end_date}...")
    
    for prov in range(1, 35):
        for pt in range(1, 6):
            # print(f"🔄 Menarik Prov: {prov} | Tipe Pasar: {pt}...")
            
            # 1. EXTRACT: Tarik dari API
            raw_data = pipeline.extract_from_api(start_date, end_date, pt, prov)
            
            # Pastikan API tidak mengembalikan error/kosong sebelum ditransformasi
            if raw_data: 
                # 2. TRANSFORM: Lempar variabel 'prov' dan 'pt' ke dalam fungsi transformasi!
                clean_df = pipeline.transform_data(raw_data, prov, pt)
                
                # Jika data berhasil dibersihkan, masukkan ke dalam List penampung
                if clean_df is not None and not clean_df.empty:
                    list_of_dataframes.append(clean_df)
                    
    # 4. LOAD (Upsert ke Database)
    if list_of_dataframes:
        # Gabungkan puluhan dataframe kecil tadi menjadi 1 tabel besar yang rapi
        final_df = pd.concat(list_of_dataframes, ignore_index=True)
        print(f"✅ Total data yang berhasil dikumpulkan: {len(final_df)} baris.")
        
        # Kirim 1 tabel besar itu ke database Supabase
        pipeline.load_to_db(final_df)
    else:
        print("⚠️ Tidak ada data baru yang ditarik dari API.")
        
    print("🎉 Daily Load Selesai!")

if __name__ == "__main__":
    main()