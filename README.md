# 🛒 PIHPS End-to-End Automated ELT Pipeline

![Python](https://img.shields.io/badge/Python-3.12-blue?logo=python&logoColor=white)
![dbt](https://img.shields.io/badge/dbt-Transformation-FF694B?logo=dbt&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Supabase-336791?logo=postgresql&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/Orchestration-GitHub_Actions-2088FF?logo=github-actions&logoColor=white)
![uv](https://img.shields.io/badge/Package_Manager-uv-purple)

## 📌 Project Overview
Pusat Informasi Harga Pangan Strategis (PIHPS) Bank Indonesia menyediakan data harga komoditas pangan yang sangat krusial untuk memantau inflasi dan daya beli masyarakat. Namun, data mentah dari API publik berformat JSON bersarang (*nested*), tidak konsisten, dan sulit dilacak perubahannya secara historis.

Proyek ini membangun **Sistem Pipa Data (ELT Pipeline) 100% Otomatis** berskala *Enterprise* yang mengekstrak data dari API Bank Indonesia, membersihkannya, dan menyajikannya ke dalam Data Warehouse (PostgreSQL) menggunakan pendekatan **Medallion Architecture**.

---

## 🏗️ Architecture & Workflow

Proyek ini mengadopsi **Medallion Architecture** (Bronze ➔ Silver ➔ Gold) untuk menjamin kualitas dan keterlacakan data:

1. **🥉 Bronze Layer (Ingestion):** - Python mengekstrak data JSON mentah dari API BI.
   - Dilengkapi mekanisme *Exponential Backoff Retry* (`Tenacity`) untuk mengatasi limitasi *rate-limiting* API.
   - Menggunakan *Checkpoint Manifest* agar penarikan data yang gagal bisa dilanjutkan tanpa mengulang dari awal.

2. **🥈 Silver Layer (Cleansing & Validation):**
   - Meratakan (*flatten*) JSON menjadi tabular (Pandas).
   - Ekstraksi metadata pintar (membedah ID Provinsi dan Tipe Pasar dari nama file via *Regex*).
   - **Shift-Left Testing:** Validasi tipe data dan penanganan *Null* secara ketat menggunakan `Pandera` sebelum masuk ke database.
   - **Idempotent Upsert:** Data dimuat ke Supabase PostgreSQL menggunakan teknik *soft change-detection* berbasis `row_hash` untuk menjamin tidak ada data duplikat (Anti-Double Counting).

3. **🥇 Gold Layer (Data Marts via dbt):**
   - Transformasi SQL di dalam *Data Warehouse* menggunakan **dbt (Data Build Tool)**.
   - Melakukan In-Warehouse Data Quality Check (Uji Relasi/Referensial).
   - Menggabungkan (*Join*) tabel fakta harga dengan Data Pengayaan (*Enrichment Data*) seperti UMP (Upah Minimum), Indeks Cuaca ONI (El Nino/La Nina), dan BBM.

---

## 🌟 Key Engineering Highlights

- **Cost-Optimized Storage:** Menghindari limitasi kuota 500MB database Supabase *Free-Tier* dengan memisahkan *Hot Layer* (Data 2025-2026 di PostgreSQL) dan *Cold/Archive Layer* (Data 2021-2024 di file Parquet/DuckDB).
- **Multi-Layer Data Quality:** Penjagaan ganda menggunakan *Pandera* di Python (struktural) dan *dbt Tests* di PostgreSQL (logika bisnis & relasional).
- **100% Serverless Automation:** Diorkestrasi secara penuh berjalan otomatis setiap jam 05:00 WIB menggunakan *GitHub Actions*.
- **Modern Tooling:** Manajemen *environment* dan paket Python menggunakan `uv` yang sangat cepat dan deterministik.

---

## 📊 Analytics Use Cases (Data Marts)
Pipa data ini menghasilkan tabel agregasi (Views) yang siap langsung dihubungkan ke BI Tools (Tableau/Metabase) untuk menjawab masalah bisnis berikut:

1. **`mart_anomali_cuaca_oni`**: Menganalisis korelasi anomali iklim (El Nino/Kekeringan Ekstrem) terhadap lonjakan harga pangan.
2. **`mart_disparitas_harga`**: Memetakan selisih margin harga komoditas dari level Produsen (Petani) hingga ke level Konsumen (Pasar Tradisional).
3. **`mart_keterjangkauan_ump`**: Memodelkan rasio beban harga sembako dibandingkan dengan Upah Minimum (UMP) masing-masing provinsi per tahun.

---

## 🚀 How to Run Locally

### Prerequisites
- Python 3.12+
- Install manajer paket `uv` (`curl -LsSf https://astral.sh/uv/install.sh | sh`)
- Akun PostgreSQL (Supabase/Lokal)

### Steps
**1. Clone the repository & Install Dependencies**
```bash
git clone [https://github.com/USERNAME_ANDA/pihps-elt-pipeline.git](https://github.com/USERNAME_ANDA/pihps-elt-pipeline.git)
cd pihps-elt-pipeline
uv sync
