import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

# 1. Load variabel lingkungan dari file .env
load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    print("❌ Error: Variabel DATABASE_URL tidak ditemukan di file .env!")
    exit(1)

print("⏳ Mencoba menyambungkan ke PostgreSQL Supabase...")

try:
    # 2. Inisialisasi engine SQLAlchemy
    engine = create_engine(DATABASE_URL)
    
    # 3. Lakukan query ringan untuk mengetes koneksi
    with engine.connect() as connection:
        result = connection.execute(text("SELECT version();"))
        version = result.fetchone()[0]
        
        print("\n✅ KONEKSI BERHASIL!")
        print(f"🖥️ Versi PostgreSQL Supabase Anda:\n   {version}\n")
        print("Fondasi database Anda siap digunakan untuk proses Upsert Lapisan Silver! 🚀")

except Exception as e:
    print("\n❌ KONEKSI GAGAL!")
    print(f"Detail Error: {e}")
    print("\n💡 Tips Perbaikan:")
    print("1. Periksa kembali apakah PASSWORD atau ID PROJECT di file .env sudah benar.")
    print("2. Pastikan laptop Anda terhubung ke internet.")
    print("3. Pastikan Supabase project Anda dalam kondisi 'Active' (tidak ter-pause).")