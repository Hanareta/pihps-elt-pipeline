import duckdb
import pandas as pd
from pathlib import Path


MERGE_SQL = """
MERGE INTO bronze.fact_harga_harian AS t
USING (
    SELECT row_hash, province_id, price_type_id, komoditas, tanggal,
        harga, is_holiday, is_imputed
    FROM df_final
) AS s
ON t.province_id = s.province_id
    AND t.price_type_id = s.price_type_id
    AND t.komoditas = s.komoditas
    AND t.tanggal = s.tanggal
WHEN MATCHED AND (
    t.harga IS DISTINCT FROM s.harga
    OR t.is_imputed IS DISTINCT FROM s.is_imputed
) THEN UPDATE SET
    harga      = s.harga,
    is_holiday = s.is_holiday,
    is_imputed = s.is_imputed,
    row_hash   = s.row_hash
WHEN NOT MATCHED THEN INSERT (
    row_hash, province_id, price_type_id, komoditas, tanggal,
    harga, is_holiday, is_imputed
) VALUES (
    s.row_hash, s.province_id, s.price_type_id, s.komoditas, s.tanggal,
    s.harga, s.is_holiday, s.is_imputed
)
"""



def load_bronze(df_final:pd.DataFrame, db_path:str):
    
    required_cols = {
        "row_hash", "province_id", "price_type_id", "komoditas",
        "tanggal", "harga", "is_holiday", "is_imputed",
    }
    
    missing = required_cols - set(df_final.columns)
    if missing:
        raise ValueError(f"df_final kehilangan kolom wajib: {missing}")
    
    if df_final.empty:
        raise ValueError(f"df_final kosong")
    
    con= duckdb.connect(db_path)
    
    try:
        con.execute("BEGIN TRANSACTION")

        # Hitung row count sebelum, untuk audit insert vs update vs unchanged
        before_count = con.execute(
            "SELECT COUNT(*) FROM bronze.fact_harga_harian"
        ).fetchone()[0]

        # Ambil hash existing utk baris yg match natural key, sebelum upsert,
        # supaya bisa bedain "updated" vs "unchanged" setelahnya
        keys_in_batch = df_final[
            ["province_id", "price_type_id", "komoditas", "tanggal"]
        ]
        con.register("df_final", df_final)
        con.register("keys_in_batch", keys_in_batch)
        existing_before = con.execute("""
            SELECT b.province_id, b.price_type_id, b.komoditas, b.tanggal, b.row_hash
            FROM bronze.fact_harga_harian b
            INNER JOIN keys_in_batch k
            ON b.province_id = k.province_id
            AND b.price_type_id = k.price_type_id
            AND b.komoditas = k.komoditas
            AND b.tanggal = k.tanggal
        """).df()

        con.execute(MERGE_SQL)

        after_count = con.execute(
            "SELECT COUNT(*) FROM bronze.fact_harga_harian"
        ).fetchone()[0]

        inserted = after_count - before_count
        matched_existing = len(existing_before)
        # updated = baris yg sudah ada sebelumnya DAN row_hash-nya berubah
        # (row_hash berubah krn salah satu kolom non-key berubah -- lihat unpivot.py)
        if matched_existing:
            merged = existing_before.merge(
                df_final[
                    ["province_id", "price_type_id", "komoditas", "tanggal", "row_hash"]
                ],
                on=["province_id", "price_type_id", "komoditas", "tanggal"],
                suffixes=("_old", "_new"),
            )
            updated = int((merged["row_hash_old"] != merged["row_hash_new"]).sum())
        else:
            updated = 0
        unchanged = matched_existing - updated

        con.execute("COMMIT")

        return {
            "total_rows_in_batch": len(df_final),
            "inserted": inserted,
            "updated": updated,
            "unchanged": unchanged,
        }

    except Exception:
        con.execute("ROLLBACK")
        raise
    finally:
        con.close()