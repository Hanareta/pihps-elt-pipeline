#!/bin/bash

# Pastikan uv sudah terinstal di sistem Anda
# Jika belum: curl -LsSf https://astral.sh/uv/install.sh | sh

echo "🚀 Memulai inisialisasi struktur proyek PIHPS ELT Pipeline..."

# 1. Membuat direktori root jika belum ada (asumsi script dijalankan di folder luar proyek)
# Jika Anda sudah berada di dalam folder proyek, lewati baris mkdir dan cd ini.
# mkdir -p pihps-elt-pipeline
# cd pihps-elt-pipeline

# 2. Sinkronisasi environment uv (membaca pyproject.toml yang sudah dibuat)
echo "📦 Menginstal dependensi menggunakan uv..."
uv venv
uv sync

# 3. Membuat struktur folder GitHub Actions
echo "📂 Membangun folder CI/CD..."
mkdir -p .github/workflows

# 4. Membuat struktur folder Data (Local Storage untuk manifest dan raw)
echo "📂 Membangun folder Data Layer..."
mkdir -p data/bronze
mkdir -p data/silver

# 5. Membuat file manifest JSON kosong untuk checkpoint backfill
echo "{}" > data/backfill_manifest.json

# 6. Membuat struktur folder Source Code (Python Scripts) berbasis Medallion
echo "📂 Membangun folder Source Code (Medallion Architecture)..."
mkdir -p src/pipeline_bronze
mkdir -p src/pipeline_silver
mkdir -p src/pipeline_gold
mkdir -p src/utils

# 7. Membuat struktur dbt untuk Gold Layer (Data Marts)
echo "📂 Membangun folder dbt Core..."
mkdir -p dbt_pihps/models/staging
mkdir -p dbt_pihps/models/marts
mkdir -p sql

# 8. Membuat file .gitignore agar folder data tidak ter-push ke GitHub
echo "Membuat file .gitignore..."
cat <<EOT >> .gitignore
# Environments
.venv/
.env

# Python
__pycache__/
*.pyc

# Data folders (Kita abaikan agar kuota Git tidak penuh)
data/bronze/
data/silver/

# dbt
dbt_pihps/target/
dbt_pihps/dbt_packages/
dbt_pihps/logs/
EOT

echo "✅ Inisialisasi Selesai! Proyek siap dikerjakan."