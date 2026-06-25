{{ config(materialized='view') }}

with raw_fakta as (
    select * from {{ source('public_schema', 'fact_harga_harian') }}
)

select
    row_hash,
    province_id,
    price_type_id,
    komoditas,
    tanggal::date as tanggal,
    harga::numeric as harga,
    is_holiday,
    is_imputed
from raw_fakta

-- Nanti saat dbt dijalankan, ia akan otomatis membuat VIEW ini di database Anda