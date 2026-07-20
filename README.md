# PIHPS Automated ELT Pipeline

![Python](https://img.shields.io/badge/Python-3.12-blue?logo=python&logoColor=white)
![dbt](https://img.shields.io/badge/dbt-Transformation-FF694B?logo=dbt&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Supabase-336791?logo=postgresql&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/Orchestration-GitHub_Actions-2088FF?logo=github-actions&logoColor=white)
![uv](https://img.shields.io/badge/Package_Manager-uv-purple)

## Project Overview

Pusat Informasi Harga Pangan Strategis (PIHPS) Bank Indonesia menyediakan data harga komoditas pangan yang penting untuk memantau inflasi dan daya beli masyarakat. Data mentah dari API publiknya berformat JSON bersarang, tidak konsisten antar provinsi/jenis pasar, dan tidak memiliki riwayat perubahan (versioning) bawaan.

Proyek ini adalah pipeline ELT skala personal/portofolio yang mengekstrak data dari API Bank Indonesia, membersihkannya, dan menyajikannya ke dalam data warehouse (PostgreSQL/Supabase) menggunakan pendekatan Medallion Architecture. Proyek ini dibangun untuk mendemonstrasikan praktik data engineering.

---

## Architecture & Workflow

Mengadopsi Medallion Architecture (Bronze → Silver → Gold):

**1. Bronze Layer (Ingestion)**
- Python mengekstrak data JSON mentah dari API BI.
- Exponential backoff retry (`Tenacity`) untuk menangani rate-limiting API.
- Checkpoint manifest agar penarikan data yang gagal di tengah jalan bisa dilanjutkan tanpa mengulang dari awal.

**2. Silver Layer (Cleansing & Validation)**
- Meratakan (flatten) JSON menjadi tabular (Pandas).
- Ekstraksi metadata dari nama file via regex (ID provinsi, tipe pasar).
- Validasi tipe data dan penanganan null menggunakan `Pandera` sebelum data masuk ke database (shift-left testing).
- Idempotent upsert ke Supabase PostgreSQL berbasis content-hash (`row_hash`) untuk mencegah duplikasi saat pipeline dijalankan ulang.

**3. Gold Layer (Data Marts via dbt)**
- Transformasi SQL menggunakan dbt.
- Uji referensial/relasi di dalam warehouse.
- Menggabungkan tabel fakta harga dengan data pengayaan (UMP, indeks cuaca ONI, harga BBM) — lihat bagian **Known Limitations** untuk catatan soal perbedaan granularitas antar sumber data ini.

---

## Key Engineering Decisions

- **Storage tiering:** untuk menghindari kuota 500MB Supabase free-tier, data historis (2021–2024) diarsipkan sebagai file Parquet di Supabase Storage bucket, sementara data aktif (2025–sekarang) disimpan di PostgreSQL untuk query cepat.
- **Data quality berlapis:** validasi struktural di level Python (Pandera) dan validasi logika bisnis/relasional di level warehouse (dbt tests).
- **Orkestrasi terjadwal:** GitHub Actions menjalankan pipeline setiap hari jam 05:00 WIB.
- **Tooling:** `uv` untuk manajemen environment dan dependency Python.

---

## Known Limitations

Bagian ini didokumentasikan secara sadar sebagai bagian dari proses evaluasi desain — bukan daftar lengkap, tapi titik-titik yang paling relevan untuk dipahami siapa pun yang ingin menilai atau melanjutkan proyek ini.

- **Monitoring kegagalan pipeline:** `[VERIFIKASI]` — belum didokumentasikan mekanisme alerting jika run terjadwal gagal (misalnya karena perubahan struktur API BI). Perlu dicatat apakah ada notifikasi otomatis atau kegagalan baru diketahui secara manual.

---

## Analytics Use Cases (Data Marts)

1. **`mart_anomali_cuaca_oni`** — korelasi anomali iklim (El Niño/La Niña, kekeringan ekstrem) terhadap lonjakan harga pangan.
2. **`mart_disparitas_harga`** — margin harga komoditas dari level produsen (petani) ke level konsumen (pasar tradisional).
3. **`mart_keterjangkauan_ump`** — rasio beban harga sembako dibandingkan UMP per provinsi per tahun.

---

## Metrics

`[VERIFIKASI]` — isi dengan angka aktual sebelum publikasi:
- Jumlah baris di `fact_harga_harian`: 4jt+
- Rentang tanggal data (hot layer / cold layer): 2025–sekarang (Postgres), 2021–2024 (Parquet)
- Runtime rata-rata pipeline per run: —
- Jumlah test Pandera & dbt, serta pass rate: —
- Frekuensi kegagalan run dalam 30 hari terakhir: —

---

## How to Run Locally

### Prerequisites
- Python 3.12+
- Package manager `uv` (`curl -LsSf https://astral.sh/uv/install.sh | sh`)
- Akun PostgreSQL (Supabase atau lokal)

### Steps

**1. Clone repository & install dependencies**
```bash
git clone https://github.com/hanareta/pihps-elt-pipeline.git
cd pihps-elt-pipeline
uv sync
```