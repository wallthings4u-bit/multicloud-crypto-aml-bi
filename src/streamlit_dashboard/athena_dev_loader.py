import random
import time
from datetime import datetime, timedelta, timezone

import duckdb
import pandas as pd
import streamlit as st

# ==============================================================================
# 初期設定・定数定義
# ==============================================================================
JST = timezone(timedelta(hours=9))

# ==============================================================================
# 関数1: デモ用の過去ログデータ（200件）を生成する
# ==============================================================================
# Athenaのtransactionsテーブルと同一スキーマで、新ルール探索用の「未検知(NONE)の怪しい取引」も含めて生成する
@st.cache_data(ttl=3600)
def generate_demo_datalake(num_rows: int = 200) -> pd.DataFrame:
    rng = random.Random(108)
    now_jst = datetime.now(JST)

    # (リスクレベル, 検知ルール, スコア, BTC, 円, 手数料sats, 手数料率, 入力数, 出力数)
    scenarios = [
        # --- 既存AMLルール検知済みパターン ---
        ("HIGH", "AML-001:HighValue,AML-004:HighFeeRate", 80, 5.4, 540_000_000, 85_000, 145.2, 2, 2),
        ("HIGH", "AML-001:HighValue", 50, 3.85, 385_000_000, 42_000, 68.5, 3, 2),
        ("MEDIUM", "AML-002:Smurfing", 40, 0.48, 48_000_000, 31_000, 45.0, 1, 18),
        ("MEDIUM", "AML-003:FanIn", 40, 0.62, 62_000_000, 38_500, 52.3, 15, 1),
        ("MEDIUM", "AML-004:HighFeeRate,AML-005:RoundAmount", 55, 0.15, 15_000_000, 55_000, 118.4, 2, 2),
        ("LOW", "AML-005:RoundAmount", 25, 0.15, 15_000_000, 12_000, 24.0, 1, 2),
        ("LOW", "AML-004:HighFeeRate", 30, 0.042, 4_200_000, 49_000, 112.0, 2, 2),
        # --- 新ルール探索用：現行ルールをすり抜けている（NONE）が怪しい取引パターン ---
        ("LOW", "NONE", 0, 2.85, 285_000_000, 35_000, 88.0, 2, 2),   # 3億円未満の高額すり抜け
        ("LOW", "NONE", 0, 1.45, 145_000_000, 28_000, 95.0, 8, 9),   # 入出力8〜9件の複合すり抜け
        ("LOW", "NONE", 0, 0.72, 72_000_000, 19_000, 76.5, 9, 2),    # 入力9件（Fan-in基準10件の直前）
        ("LOW", "NONE", 0, 0.55, 55_000_000, 18_500, 64.0, 2, 9),    # 出力9件（Smurfing基準10件の直前）
        ("LOW", "NONE", 0, 0.0185, 1_850_000, 6_500, 15.2, 1, 2),    # 通常の小口取引
    ]

    records = []
    for i in range(num_rows):
        sev, rules, score, btc, jpy, fee_sats, fee_rate, vin, vout = scenarios[i % len(scenarios)]
        # 直近7日間（168時間）にバランスよく分散させる
        dt = now_jst - timedelta(minutes=i * 45, seconds=rng.randint(0, 59))
        txid = "".join(rng.choices("0123456789abcdef", k=64))
        records.append(
            {
                "txid": txid,
                "total_btc": round(btc + rng.uniform(-0.005, 0.005), 8),
                "total_jpy": round(jpy + rng.randint(-500_000, 500_000), 2),
                "btc_jpy_rate": 100_000_000.0,
                "fee_sats": fee_sats + rng.randint(-1_000, 2_000),
                "fee_rate_sat_vb": round(fee_rate + rng.uniform(-3.0, 5.0), 2),
                "vin_count": vin,
                "vout_count": vout,
                "aml_score": score,
                "severity": sev,
                "triggered_rules": rules,
                "detected_at_jst": dt.isoformat(),
                "year": dt.strftime("%Y"),
                "month": dt.strftime("%m"),
                "day": dt.strftime("%d"),
            }
        )

    return pd.DataFrame(records)

# ==============================================================================
# 関数2: DuckDBを使ってローカルDataFrameに対してSQLを実行する
# ==============================================================================
# Athenaのテーブル名指定をローカル変数名に置換し、実際にSQLクエリを実行して結果と統計を返す
def execute_dev_query(sql: str) -> tuple[pd.DataFrame, dict]:
    start_time = time.perf_counter()
    transactions = generate_demo_datalake(num_rows=200)  # noqa: F841 (DuckDBが変数名で参照)

    local_sql = sql.replace("crypto_aml_db.transactions", "transactions")
    con = duckdb.connect(database=":memory:")
    df = con.execute(local_sql).df()
    elapsed_ms = int((time.perf_counter() - start_time) * 1000)

    meta = {
        "is_demo": True,
        "execution_time_ms": elapsed_ms,
        "data_scanned_kb": round(len(transactions) * 0.25, 1),
        "query_execution_id": "dev-local-duckdb",
    }
    return df, meta
