{{ config(materialized='view') }}

with fact_harga as (
    -- Kita ambil dari model staging yang sudah bersih
    select * from {{ ref('stg_fact_harga') }}
    -- Filter hanya hari kerja yang datanya valid (bukan libur/imputasi)
    where is_holiday = false and is_imputed = false
),

dim_wilayah as (
    select * from {{ source('public_schema', 'dim_wilayah') }}
),

dim_oni as (
    select * from {{ source('public_schema', 'dim_oni') }}
)

-- Proses Penggabungan (Merajut Bintang)
select
    date_trunc('month', f.tanggal)::date as bulan_analisis,
    w.pulau,
    w.provinsi,
    f.komoditas,
    o.kondisi as status_cuaca,
    o.indeks_oni,
    -- Hitung rata-rata harga bulanan per provinsi
    round(avg(f.harga), 2) as rata_rata_harga
from fact_harga f
left join dim_wilayah w 
    on f.province_id = w.prov_id
left join dim_oni o 
    -- Relasi berdasarkan Tahun dan Bulan
    on extract(year from f.tanggal) = o.tahun 
    and extract(month from f.tanggal) = o.bulan
where 
    -- Fokus analisis pada harga di level konsumen akhir (Pasar Tradisional)
    f.price_type_id = 1 
group by 
    1, 2, 3, 4, 5, 6