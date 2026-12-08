import io
import os
import random
from datetime import datetime, timedelta, timezone

import pandas as pd
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError 
from azure.storage.blob import BlobServiceClient

CONTAINER_NAME = "aml-transactions"
JST = timezone(timedelta(hours=9))

# AML 検知ルール定義マスタ（Power BI と共通）
RULE_MASTER = {
    "AML-001:HighValue": "【高額送金】取引額が3億円以上、または30.0 BTC以上の大口移動（スコア +50）",
    "AML-002:Smurfing": "【小口分散送金】入力2以下から出力10以上へ同時送金するばら撒き手口（スコア +40）",
    "AML-003:FanIn": "【資金集約】入力10以上から出力2以下へ資金を1箇所にまとめる手口（スコア +40）",
    "AML-004:HighFeeRate": "【異常高手数料】100 sat/vB超の異常に高い手数料による急ぎの資金移動（スコア +30）",
    "AML-005:RoundAmount": "【Structuring疑い】100万円以上かつ0.1 BTC単位で綺麗に割り切れる送金（スコア +25）",
}

# 英語カラム名から日本語表示名への変換マップ
COLUMN_RENAME_MAP = {
    "detected_at_jst": "検知日時",
    "severity": "リスクレベル",
    "triggered_rules": "検知ルール",
    "total_jpy": "送金総額（円）",
    "fee_sats": "手数料総額（sats）",
    "fee_rate_sat_vb": "手数料率（sat/vB）",
    "vin_count": "入力数",
    "vout_count": "出力数",
    "txid": "トランザクションID",
}


# Azure Blob Storage の接続文字列を取得（環境変数優先、未設定時は Streamlit Secrets を参照）
def get_connection_string() -> str | None:
    env_conn = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
    if env_conn:
        return env_conn
    try:
        return st.secrets.get("AZURE_STORAGE_CONNECTION_STRING")
    except StreamlitSecretNotFoundError:
        return None


# デモ用のサンプル取引データ（30件）を生成
def generate_demo_transactions(num_rows: int = 30) -> pd.DataFrame:
    rng = random.Random(42)
    now_jst = datetime.now(JST).replace(tzinfo=None)

    scenarios = [
        ("HIGH", "AML-001:HighValue, AML-004:HighFeeRate", 540_000_000, 85_000, 145.2, 2, 2),
        ("HIGH", "AML-001:HighValue", 385_000_000, 42_000, 68.5, 3, 2),
        ("MEDIUM", "AML-002:Smurfing", 48_000_000, 31_000, 45.0, 1, 18),
        ("MEDIUM", "AML-003:FanIn", 62_000_000, 38_500, 52.3, 15, 1),
        ("MEDIUM", "AML-004:HighFeeRate, AML-005:RoundAmount", 15_000_000, 55_000, 118.4, 2, 2),
        ("LOW", "AML-005:RoundAmount", 15_000_000, 12_000, 24.0, 1, 2),
        ("LOW", "AML-004:HighFeeRate", 4_200_000, 49_000, 112.0, 2, 2),
        ("LOW", "NONE", 1_850_000, 6_500, 15.2, 1, 2),
    ]

    records = []
    for i in range(num_rows):
        sev, rules, base_jpy, fee_sats, fee_rate, vin, vout = scenarios[i % len(scenarios)]
        # タイムスタンプに少しずつ変化をつけてライブ感を演出
        dt = now_jst - timedelta(minutes=i * 3, seconds=rng.randint(0, 59))
        txid = "".join(rng.choices("0123456789abcdef", k=64))
        records.append(
            {
                "detected_at_jst": dt,
                "severity": sev,
                "triggered_rules": rules,
                "total_jpy": base_jpy + rng.randint(-500_000, 500_000),
                "fee_sats": fee_sats + rng.randint(-1_000, 2_000),
                "fee_rate_sat_vb": round(fee_rate + rng.uniform(-3.0, 5.0), 1),
                "vin_count": vin,
                "vout_count": vout,
                "txid": txid,
            }
        )

    df = pd.DataFrame(records)
    return df.rename(columns=COLUMN_RENAME_MAP)


# Azure Blob Storage から最新 Parquet ファイルを取得（未設定時はデモデータと is_demo=True を返す）
@st.cache_data(ttl=25)
def load_latest_transactions(max_files: int = 20) -> tuple[pd.DataFrame, bool]:
    conn_str = get_connection_string()
    if not conn_str:
        return generate_demo_transactions(num_rows=30), True

    blob_service = BlobServiceClient.from_connection_string(conn_str)
    container_client = blob_service.get_container_client(CONTAINER_NAME)

    blobs = sorted(
        [b for b in container_client.list_blobs() if b.name.endswith(".parquet")],
        key=lambda b: b.last_modified,
        reverse=True,
    )[:max_files]

    dfs = []
    for blob in blobs:
        data = container_client.download_blob(blob.name).readall()
        dfs.append(pd.read_parquet(io.BytesIO(data)))

    if not dfs:
        return pd.DataFrame(), False

    df = pd.concat(dfs, ignore_index=True)
    df["detected_at_jst"] = pd.to_datetime(df["detected_at_jst"])
    return df.rename(columns=COLUMN_RENAME_MAP), False
