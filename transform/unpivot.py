import pandas as pd
import re
import hashlib
import holidays

def unpivot(raw_json, prov_id, pt_id):
    df = pd.DataFrame(raw_json)

    if 'level' in df.columns:
        df = df[df['level'] == 2].copy()

    if 'name' in df.columns:
        df.rename(columns={'name': 'komoditas'}, inplace=True)

    id_vars = [col for col in df.columns if col in ['no', 'komoditas', 'level']]
    date_columns = [col for col in df.columns if re.match(r'\d{2}/\d{2}/\d{4}', col)]

    df_melted = pd.melt(
        df,
        id_vars=id_vars,
        value_vars=date_columns,
        var_name='tanggal',
        value_name='harga'
    )

    # Parse ke datetime dulu — JANGAN diubah ke string sebelum logic holiday selesai
    df_melted['tanggal'] = pd.to_datetime(df_melted['tanggal'], format='%d/%m/%Y')
    df_melted['province_id'] = prov_id
    df_melted['price_type_id'] = pt_id

    df_melted['is_holiday'] = False
    df_melted['is_imputed'] = False

    # Jika harga "-", biasanya menandakan hari libur/akhir pekan (tidak ada survei)
    id_holidays = holidays.Indonesia(years=df_melted['tanggal'].dt.year.unique().tolist())
    df_melted['is_holiday'] = df_melted['tanggal'].dt.date.isin(id_holidays)

    non_holiday_dash_mask = (df_melted['harga'] == '-') & (~df_melted['is_holiday'])
    df_melted.loc[non_holiday_dash_mask, 'is_imputed'] = True

    # Jika harga benar-benar kosong (indikasi gangguan tarikan API)
    imputed_mask = df_melted['harga'].isna() | (df_melted['harga'] == '')
    df_melted.loc[imputed_mask, 'is_imputed'] = True

    # Bersihkan koma dan ubah harga menjadi float, yang error/libur akan otomatis jadi NaN
    df_melted['harga'] = df_melted['harga'].astype(str).str.replace(',', '')
    df_melted['harga'] = pd.to_numeric(df_melted['harga'], errors='coerce')

    # Baru sekarang konversi ke string, setelah semua operasi datetime selesai
    df_melted['tanggal'] = df_melted['tanggal'].dt.strftime('%Y-%m-%d')

    # Pembuatan Row Hash Vectorized
    unique_string = (
        df_melted['province_id'].astype(str) + "_" +
        df_melted['price_type_id'].astype(str) + "_" +
        df_melted['komoditas'] + "_" +
        df_melted['tanggal']
    )
    df_melted['row_hash'] = [hashlib.md5(val.encode('utf-8')).hexdigest() for val in unique_string]

    final_columns = ['row_hash', 'province_id', 'price_type_id', 'komoditas', 'tanggal', 'harga', 'is_holiday', 'is_imputed']
    df_final = df_melted[final_columns]

    return df_final