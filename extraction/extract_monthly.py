import json
from extraction.api_client import BIWebclient
from extraction.config import MANIFEST_PATH,RAW_JSON_DIR
from datetime import datetime, timedelta
import calendar
from pathlib import Path
import time

client = BIWebclient()

def load_manifest():
    with open(MANIFEST_PATH, 'r', encoding='utf-8') as f:
        return json.load(f)

def save_manifest(manifest):
    with open(MANIFEST_PATH, 'w', encoding='utf-8') as f:
        json.dump(manifest, f, indent=4, ensure_ascii=False)
        
        
def get_ongoing_month(manifest):
    for month, month_info in manifest['month'].items():
        if month_info.get('status') == 'ongoing':
            return month
    return None

def month_end_date_str(mont_str:str):
    year, month = map(int, mont_str.split("-"))
    _,max_days = calendar.monthrange(year, month)
    return f"{mont_str}-{max_days:02d}"

def next_month_str(month_str:str):
    year, month = map(int, month_str.split("-"))
    if month == 12:
        return f"{year + 1}-01"
    return f"{year}-{month+1:02d}"

def extract_data_per_month(month_str, start_date_str, end_date_str):
    for prov in range(1,35):
        for pt in range(1,6):
            
            print(f"prov_id: {prov} untuk pt: {pt} ({start_date_str} s/d {end_date_str})")
            raw_data = client.fetch_data(start_date=start_date_str, end_date=end_date_str, price_type_id=pt, province_id=prov, tipe_laporan=1)
            
            filename = f"pihps_raw_{month_str}_prov{prov:02d}_pt{pt}_tl1.json"
            with open(Path(RAW_JSON_DIR)/filename, 'w', encoding='utf-8') as f:
                json.dump(raw_data, f, ensure_ascii=False)
            time.sleep(2)
            

def main():
    manifest = load_manifest()
    current_month = get_ongoing_month(manifest)
    if current_month is None:
        raise RuntimeError("Tidak ada bulan berstatus 'ongoing' di manifest.")

    yesterday = datetime.now().date() - timedelta(days=1)

    while True:
        start_date_str = f"{current_month}-01"
        start_date = datetime.strptime(start_date_str, "%Y-%m-%d").date()

        if start_date > yesterday:
            print(f"Bulan {current_month} belum dimulai, berhenti.")
            break

        month_last_day = datetime.strptime(month_end_date_str(current_month), "%Y-%m-%d").date()
        end_date = min(yesterday, month_last_day)
        end_date_str = end_date.strftime("%Y-%m-%d")

        print(f"Menarik data {current_month}: {start_date_str} s/d {end_date_str}")
        extract_data_per_month(current_month, start_date_str, end_date_str)

        now_str = datetime.now().isoformat()
        manifest['month'][current_month]['last_pulled_at'] = now_str

        if end_date == month_last_day:
            manifest['month'][current_month]['status'] = 'completed'
            manifest['last_updated'] = now_str
            save_manifest(manifest)

            current_month = next_month_str(current_month)
            manifest['month'].setdefault(current_month, {"status": "ongoing", "last_pulled_at": ""})
            save_manifest(manifest)
        else:
            manifest['month'][current_month]['status'] = 'ongoing'
            manifest['last_updated'] = now_str
            save_manifest(manifest)
            break


if __name__ == "__main__":
    main()                
                





