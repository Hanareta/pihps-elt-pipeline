# PIHPS Data Warehouse

ELT pipeline yang mengambil data harga pangan harian dari API Pusat Informasi Harga Pangan Strategis (PIHPS) Bank Indonesia, membersihkannya, dan memuatnya ke dalam data warehouse lokal berbasis DuckDB dengan skema star schema — untuk mendukung analisis disparitas harga, korelasi iklim (ONI), dan pass-through harga BBM ke komoditas pangan di Indonesia.

## Overview

- **Sumber data**: API resmi PIHPS Bank Indonesia (harga pangan harian per wilayah/pasar), digabung dengan data iklim ONI (Oceanic Niño Index) sebagai dimensi eksternal.
- **Tujuan**: menyediakan lapisan data yang bersih dan terstruktur untuk analisis harga pangan — bukan sekadar dashboard, tapi warehouse yang siap dipakai untuk studi disparitas harga antar wilayah, korelasi dengan iklim, dan efek harga BBM.
- **Status saat ini**: pipeline berjalan *manual* (belum scheduled), menggunakan Python + pandas untuk extract-transform, dan DuckDB sebagai target load. dbt belum diimplementasikan — direncanakan sebagai langkah berikutnya untuk lapisan transformasi.

## Arsitektur

```
[PIHPS API] ──┐
              ├──> Extract (Python) ──> Transform (pandas) ──> Load ──> [DuckDB]
[ONI dataset]─┘
```

**Tech stack:**
- Python 3.12
- pandas — extraction & transformation
- DuckDB — warehouse target (lokal, file-based)
- uv — dependency management

**Skema warehouse (star schema):**

| Tabel | Tipe | Keterangan |
|---|---|---|
| `fact_harga_harian` | Fact | Harga pangan harian per pasar/wilayah/komoditas |
| `dim_wilayah` | Dimension | Wilayah geografis |
| `dim_pasar` | Dimension | Pasar/lokasi pengambilan harga |
| `dim_bbm` | Dimension | Harga BBM (untuk analisis pass-through) |
| `dim_oni` | Dimension | Oceanic Niño Index (data iklim eksternal) |
| `dim_ump` | Dimension | Upah Minimum Provinsi |

**Catatan jujur**: pipeline ini belum production-grade — tidak ada scheduling otomatis, belum ada layer dbt untuk transformasi terdeklarasi, dan belum ada observability/monitoring. Ini adalah tahap pembangunan portfolio yang mendemonstrasikan desain data warehouse dari sumber API publik ke skema analitik, bukan sistem yang sudah di-deploy untuk production use.
