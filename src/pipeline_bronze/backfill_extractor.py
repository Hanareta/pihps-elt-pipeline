import os
import json
import logging
import time
import random
from datetime import datetime, timedelta
import requests
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from dotenv import load_dotenv

# Setup Logging agar kita bisa melihat progres di terminal
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Load variabel dari .env
load_dotenv()
API_URL = os.getenv("PIHPS_API_URL", "https://www.bi.go.id/hargapangan/WebSite/TabelHarga/GetGridDataDaerah") 
MANIFEST_FILE = "data/backfill_manifest.json"
BRONZE_DIR = "data/bronze"

def load_manifest():
    """Membaca file manifest untuk mengecek bulan apa saja yang sudah berhasil diunduh."""
    if not os.path.exists(MANIFEST_FILE):
        return {"completed_months": []}
    
    # Tambahkan pengecekan ukuran file, jika kosong (0 byte) kembalikan default
    if os.path.getsize(MANIFEST_FILE) == 0:
        return {"completed_months": []}

    with open(MANIFEST_FILE, "r") as f:
        try:
            data = json.load(f)
            # Pastikan key 'completed_months' selalu ada, meskipun file JSON-nya valid tapi isinya berbeda
            if "completed_months" not in data:
                data["completed_months"] = []
            return data
        except json.JSONDecodeError:
            return {"completed_months": []}

def save_manifest(manifest_data):
    """Menyimpan progres ke file manifest."""
    with open(MANIFEST_FILE, "w") as f:
        json.dump(manifest_data, f, indent=4)

# Sabuk Pengaman: Retry maksimal 5 kali. 
# Tunggu mulai dari 2 detik, lalu 4s, 8s, 16s, dst. (Maksimal tunggu 60s per percobaan)
@retry(
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=2, min=2, max=60),
    retry=retry_if_exception_type((requests.exceptions.RequestException, requests.exceptions.Timeout)),
    reraise=True
)
def fetch_api_data_with_backoff(start_date, end_date, price_type_id, province_id, tipe_laporan):
    """Menarik data dari API PIHPS dengan penanganan error."""
    logger.info(f"Mengunduh data {start_date} sd {end_date} (Provinsi: {province_id}, PriceType: {price_type_id}, Laporan: {tipe_laporan})...")
    
    # Menyiapkan parameter sesuai struktur URL asli BI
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
    
    # Header khusus untuk menyamar sebagai browser dan request AJAX (Mencegah blokir WAF)
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": "https://www.bi.go.id/hargapangan/WebSite/TabelHarga/Daerah"
    }
    
    response = requests.get(API_URL, params=params, headers=headers, timeout=30)
    response.raise_for_status() # Akan memicu retry jika status code 4xx atau 5xx
    
    try:
        return response.json()
    except json.JSONDecodeError:
        # API BI kadang mengembalikan halaman HTML jika sedang gangguan / WAF aktif
        raise requests.exceptions.RequestException(f"Respon bukan JSON (Mungkin diblokir): {response.text[:100]}")

def run_backfill(start_year=2021, end_year=2026):
    """Menjalankan proses backfill historis dengan metode chunking per bulan."""
    manifest = load_manifest()
    completed = set(manifest.get("completed_months", []))
    
    # Loop dari tahun 2021 hingga tahun target
    for year in range(start_year, end_year + 1):
        for prov in range(1, 35): # Asumsi ID Provinsi 1-34
            for month in range(1, 13):
                # Batasi agar tidak menarik bulan di masa depan untuk tahun berjalan
                if year == 2026 and month > datetime.now().month:
                    continue
                
                # Hitung akurat hari terakhir dalam bulan tersebut
                if month == 12:
                    next_month = datetime(year + 1, 1, 1)
                else:
                    next_month = datetime(year, month + 1, 1)
                last_day = (next_month - timedelta(days=1)).day
                
                start_date = f"{year}-{month:02d}-01"
                end_date = f"{year}-{month:02d}-{last_day:02d}" 
                
                # Loop price_type_id (1-5). tipe_laporan dikunci ke 1 (Data Harian)
                for pt in range(1, 6):
                    tl = 1 # 1 = Laporan Harian
                    
                    # [PERBAIKAN KRITIS]: Tambahkan 'prov' ke chunk_key agar file tidak saling timpa!
                    chunk_key = f"{year}-{month:02d}_prov{prov:02d}_pt{pt}_tl{tl}"
                    
                    # CEK CHECKPOINT: Lewati jika chunk ini sudah pernah berhasil diunduh
                    if chunk_key in completed:
                        logger.info(f"⏩ Melewati {chunk_key}, sudah ada di manifest.")
                        continue
                    
                    try:
                        # 1. Ekstrak data dari API
                        raw_data = fetch_api_data_with_backoff(start_date, end_date, pt, prov, tl)
                        
                        # 2. Simpan ke Bronze Layer (Data Mentah)
                        file_path = os.path.join(BRONZE_DIR, f"pihps_raw_{chunk_key}.json")
                        with open(file_path, "w") as f:
                            json.dump(raw_data, f)
                            
                        logger.info(f"✅ Berhasil menyimpan {file_path}")
                        
                        # 3. Catat di manifest bahwa kombinasi ini SUKSES
                        manifest["completed_months"].append(chunk_key)
                        save_manifest(manifest)
                        
                        # [PERBAIKAN SINTAKS]: randint hanya butuh 2 parameter
                        jeda = random.randint(1, 3)
                        logger.info(f"⏳ Jeda {jeda} detik menghindari rate-limit...")
                        time.sleep(jeda)
                        
                    except Exception as e:
                        logger.error(f"❌ Gagal mengunduh data untuk {chunk_key} setelah beberapa kali percobaan. Error: {e}")
                        logger.info("Proses backfill dihentikan sementara. Anda bisa menjalankannya lagi nanti.")
                        return # Hentikan fungsi dengan aman

if __name__ == "__main__":
    logger.info("🚀 Memulai proses Historical Backfill ke Bronze Layer...")
    # Anda bisa mengatur rentang tahun di sini
    run_backfill(start_year=2021, end_year=2026)
    logger.info("Proses Selesai!")