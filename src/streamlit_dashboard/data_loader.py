import io
import os
import pandas as pd
import streamlit as st
from azure.storage.blob import BlobServiceClient

CONTAINER_NAME = "aml-transactions"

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


# Azure Blob Storage の接続文字列を取得（Streamlit Secrets 優先、未設定時は環境変数を参照）
def get_connection_string() -> str | None:
    env_conn = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
    if env_conn:
        return env_conn
    try:
        return st.secrets.get("AZURE_STORAGE_CONNECTION_STRING")
    except Exception:
        return None

# Azure Blob Storage から最新 Parquet ファイルを取得し、日本語列名に整形して返す（25秒キャッシュ）
@st.cache_data(ttl=25)
def load_latest_transactions(max_files: int = 20) -> pd.DataFrame:
    conn_str = get_connection_string()
    if not conn_str:
        st.error("AZURE_STORAGE_CONNECTION_STRING が設定されていません。")
        return pd.DataFrame()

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
        return pd.DataFrame()

    df = pd.concat(dfs, ignore_index=True)
    df["detected_at_jst"] = pd.to_datetime(df["detected_at_jst"])
    return df.rename(columns=COLUMN_RENAME_MAP)
