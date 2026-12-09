import os
import time

import boto3
import pandas as pd
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

# ==============================================================================
# 初期設定・定数定義
# ==============================================================================
DEFAULT_DATABASE = "crypto_aml_db"
DEFAULT_WORKGROUP = "crypto-aml-workgroup"

# Athenaのクエリ結果はすべて文字列で返ってくるため、数値に変換する対象カラムを定義
NUMERIC_COLS = [
    "total_btc",
    "total_jpy",
    "btc_jpy_rate",
    "fee_sats",
    "fee_rate_sat_vb",
    "vin_count",
    "vout_count",
    "aml_score",
]


# ==============================================================================
# 関数1: 設定値（環境変数 / Streamlit Secrets）の取得
# ==============================================================================
# OSの環境変数を優先して読み込み、未設定の場合は Streamlit Secrets を参照する
def get_aws_config(key: str, default: str | None = None) -> str | None:
    val = os.getenv(key)
    if val:
        return val
    try:
        return st.secrets.get(key, default)
    except StreamlitSecretNotFoundError:
        return default


# ==============================================================================
# 関数2: AWS認証情報とAthena環境が利用可能かチェックする
# ==============================================================================
# 本番Athenaへ接続できる状態か判定する（Falseの場合は自動でデモモードへ移行）
def is_aws_available() -> bool:
    # ワークグループ名が空の場合は接続不可とみなす
    if not get_aws_config("ATHENA_WORKGROUP", DEFAULT_WORKGROUP):
        return False

    try:
        region = get_aws_config("AWS_DEFAULT_REGION", "ap-northeast-1")
        session = boto3.Session(region_name=region)
        # IAMロール・環境変数・~/.aws/credentials のいずれかで認証情報が取れるか確認
        return session.get_credentials() is not None
    except Exception:  # noqa: BLE001
        return False


# ==============================================================================
# 関数3: 本番 Amazon Athena にSQLを送信し、結果を DataFrame で取得する
# ==============================================================================
# AthenaでSQLを非同期実行し、完了後に結果データと実行統計（スキャン量等）を返す
def execute_prod_query(sql: str) -> tuple[pd.DataFrame, dict]:
    region = get_aws_config("AWS_DEFAULT_REGION", "ap-northeast-1")
    database = get_aws_config("GLUE_DATABASE_NAME", DEFAULT_DATABASE)
    workgroup = get_aws_config("ATHENA_WORKGROUP", DEFAULT_WORKGROUP)

    client = boto3.client("athena", region_name=region)

    # 1. Athenaへクエリ実行をリクエスト（Athenaは非同期実行のため、まずクエリIDだけ返る）
    res = client.start_query_execution(
        QueryString=sql,
        QueryExecutionContext={"Database": database},
        WorkGroup=workgroup,
    )
    qid = res["QueryExecutionId"]

    # 2. クエリが完了（SUCCEEDED / FAILED / CANCELLED）するまで0.5秒おきに状態確認
    while True:
        status_res = client.get_query_execution(QueryExecutionId=qid)
        state = status_res["QueryExecution"]["Status"]["State"]
        if state in ("SUCCEEDED", "FAILED", "CANCELLED"):
            break
        time.sleep(0.5)

    # 失敗・キャンセル時はエラー理由（スキャン上限超過やSQL構文エラー等）を画面に表示するため例外化
    if state != "SUCCEEDED":
        reason = status_res["QueryExecution"]["Status"].get("StateChangeReason", "Unknown error")
        raise RuntimeError(f"Athena クエリ失敗 ({state}): {reason}")

    # 3. 実行統計（処理時間やスキャンしたデータ量）を抽出してUI表示用にまとめる
    stats = status_res["QueryExecution"].get("Statistics", {})
    meta = {
        "is_demo": False,
        "execution_time_ms": stats.get("EngineExecutionTimeInMillis", 0),
        "data_scanned_kb": round(stats.get("DataScannedInBytes", 0) / 1024, 2),
        "query_execution_id": qid,
    }

    # 4. 検索結果をページ単位で全件取得（1ページ目の1行目はカラム名ヘッダなので分離）
    paginator = client.get_paginator("get_query_results")
    rows, headers = [], []
    for page_idx, page in enumerate(paginator.paginate(QueryExecutionId=qid)):
        result_rows = page["ResultSet"]["Rows"]
        if page_idx == 0 and result_rows:
            headers = [col.get("VarCharValue", "") for col in result_rows[0]["Data"]]
            result_rows = result_rows[1:]  # ヘッダ行をスキップしてデータ行だけ残す
        for r in result_rows:
            rows.append([col.get("VarCharValue") for col in r["Data"]])

    # 5. pandas DataFrame に変換し、数値カラムを文字列から数値型へキャスト
    df = pd.DataFrame(rows, columns=headers)
    for col in NUMERIC_COLS:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    return df, meta

