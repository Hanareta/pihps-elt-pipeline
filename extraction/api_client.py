import json
import time
from datetime import datetime
import requests
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from extraction.config import API_PIHPS_URL, HEADERS

class BIWebclient:
    def __init__(self):
        self.session = requests.session()
        self.session.headers.update(HEADERS)
        
    @retry(
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=2, min=2, max=60),
        retry=retry_if_exception_type((requests.exceptions.RequestException, requests.exceptions.Timeout)),
        reraise=True
    )
    def fetch_data(self, start_date: str, end_date: str, price_type_id: int, province_id: int, tipe_laporan: int = 1) -> list:
        params = {
            "price_type_id": price_type_id,
            "comcat_id": "",
            "province_id": province_id,
            "regency_id":"",
            "market_id":"",
            "tipe_laporan": tipe_laporan,
            "start_date": start_date,
            "end_date": end_date,
            "_": int(datetime.now().timestamp()*1000)
        }
        
        response = self.session.get(API_PIHPS_URL, params=params, timeout=30)
        response.raise_for_status()
        
        try:
            res_json = response.json()
            if "data" in res_json:
                return res_json["data"]
            else:
                raise requests.exceptions.RequestException("Format response API berubah, key data tidak ditemukan.")
        except (json.JSONDecodeError, TypeError):
            
            raise requests.exceptions.RequestException(
                f"Respon bukan JSON yang valid. kemungkinan diblokir atau server error. cuplikan: {response.text[:150]}"
            )