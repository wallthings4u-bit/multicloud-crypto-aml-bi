from datetime import datetime, timedelta, timezone

# ==============================================================================
# 初期設定・画面選択肢マスタ定義（業務担当者による新ルールしきい値探索用）
# ==============================================================================
JST = timezone(timedelta(hours=9))

# 期間の選択肢と遡り時間数のマッピング
PERIOD_OPTIONS = {
    "直近 1時間以内": 1,
    "直近 6時間以内": 6,
    "直近 24時間以内": 24,
    "直近 7日間以内": 24 * 7,
    "直近 30日間以内": 24 * 30,
}

# 並び順・Top N 抽出の選択肢（ラベル -> (ORDER BY句, 強制LIMIT値 or None)）
SORT_OPTIONS = {
    "最新検知順（新着ログ）": ("detected_at_jst DESC", None),
    "送金額ランキング Top 10": ("total_jpy DESC", 10),
    "リスクスコア順（危険度高い順）": ("aml_score DESC, total_jpy DESC", None),
    "手数料率高い順（急ぎ送金探索）": ("fee_rate_sat_vb DESC", None),
    "入力数が多い順（Fan-in集約探索）": ("vin_count DESC, total_jpy DESC", None),
    "出力数が多い順（Smurfing分散探索）": ("vout_count DESC, total_jpy DESC", None),
}

# 金額フィルタの選択肢（ラベル -> 円下限値）
AMOUNT_OPTIONS = {
    "指定なし（全金額）": 0,
    "100万円以上（Structuring基準）": 1_000_000,
    "1,000万円以上（大口取引）": 10_000_000,
    "5,000万円以上（準高額取引）": 50_000_000,
    "1億円以上（超大口取引）": 100_000_000,
    "3億円以上（AML-001 現行基準）": 300_000_000,
}

# 手数料率フィルタの選択肢（ラベル -> sat/vB下限値）
FEE_RATE_OPTIONS = {
    "指定なし": 0.0,
    "50 sat/vB以上（やや急ぎ）": 50.0,
    "100 sat/vB以上（AML-004 現行基準）": 100.0,
    "200 sat/vB以上（超緊急・異常高騰）": 200.0,
}

# 口座数（入力数・出力数）フィルタの選択肢（ラベル -> 件数下限値）
IO_COUNT_OPTIONS = {
    "指定なし": 0,
    "5件以上（中規模）": 5,
    "10件以上（AML-002/003 現行基準）": 10,
    "20件以上（大規模）": 20,
    "50件以上（超大規模・自動ツール疑い）": 50,
}

# 検知ルールの選択肢（日本語ラベル -> SQL条件式）
RULE_FILTER_OPTIONS = {
    "すべて（正常取引 NONE を含む）": None,
    "未検知のみ（NONE のみ＝新ルール候補の探索）": "triggered_rules = 'NONE'",
    "いずれかのAMLルールに該当（NONE を除外）": "triggered_rules != 'NONE'",
    "AML-001: 高額送金（3億円超 / 30BTC以上）": "triggered_rules LIKE '%AML-001%'",
    "AML-002: 小口分散送金（Smurfing）": "triggered_rules LIKE '%AML-002%'",
    "AML-003: 多口座からの資金集約（Fan-in）": "triggered_rules LIKE '%AML-003%'",
    "AML-004: 異常高手数料（100 sat/vB超）": "triggered_rules LIKE '%AML-004%'",
    "AML-005: キリ番送金（Structuring疑い）": "triggered_rules LIKE '%AML-005%'",
}

# ==============================================================================
# 関数1: 画面で指定された探索条件からAthena用のSQL文を自動組み立てする
# ==============================================================================
# 業務担当者が選んだ各種しきい値から、新ルール検証用のSELECT文を生成する
def build_search_sql(
    period_label: str,
    sort_label: str,
    severities: list[str],
    rule_label: str,
    amount_label: str,
    fee_rate_label: str,
    min_vin_label: str,
    min_vout_label: str,
    txid_keyword: str,
    limit_rows: int,
) -> str:
    hours = PERIOD_OPTIONS[period_label]
    order_clause, forced_limit = SORT_OPTIONS[sort_label]
    min_jpy = AMOUNT_OPTIONS[amount_label]
    min_fee_rate = FEE_RATE_OPTIONS[fee_rate_label]
    min_vin = IO_COUNT_OPTIONS[min_vin_label]
    min_vout = IO_COUNT_OPTIONS[min_vout_label]
    rule_clause = RULE_FILTER_OPTIONS[rule_label]

    now_jst = datetime.now(JST)
    start_jst = now_jst - timedelta(hours=hours)

    # 1. パーティション絞り込み（S3スキャンコスト削減のため対象日のパーティションを列挙）
    date_cursor = start_jst.date()
    end_date = now_jst.date()
    partition_clauses = []
    while date_cursor <= end_date:
        partition_clauses.append(
            f"(year = '{date_cursor.strftime('%Y')}' "
            f"AND month = '{date_cursor.strftime('%m')}' "
            f"AND day = '{date_cursor.strftime('%d')}')"
        )
        date_cursor += timedelta(days=1)

    where_conditions = [f"({' OR '.join(partition_clauses)})"]

    # 2. 正確な日時範囲フィルタ
    where_conditions.append(f"detected_at_jst >= '{start_jst.isoformat()}'")

    # 3. リスクレベル条件（HIGH / MEDIUM / LOW）
    if severities:
        quoted_sev = ", ".join(f"'{s}'" for s in severities)
        where_conditions.append(f"severity IN ({quoted_sev})")
    else:
        where_conditions.append("1 = 0")

    # 4. 検知ルール条件（NONEのみ抽出で「既存ルールをすり抜けた怪しい取引」も探せる）
    if rule_clause:
        where_conditions.append(rule_clause)

    # 5. 金額・手数料率・入出力数のしきい値条件
    if min_jpy > 0:
        where_conditions.append(f"total_jpy >= {min_jpy}")
    if min_fee_rate > 0:
        where_conditions.append(f"fee_rate_sat_vb >= {min_fee_rate}")
    if min_vin > 0:
        where_conditions.append(f"vin_count >= {min_vin}")
    if min_vout > 0:
        where_conditions.append(f"vout_count >= {min_vout}")

    # 6. トランザクションID部分一致（英数字のみ許可してSQLインジェクション防止）
    clean_txid = "".join(c for c in txid_keyword.strip() if c.isalnum())
    if clean_txid:
        where_conditions.append(f"txid LIKE '%{clean_txid}%'")

    where_sql = "\n  AND ".join(where_conditions)
    final_limit = forced_limit if forced_limit is not None else limit_rows

    return f"""SELECT
    txid,
    detected_at_jst,
    severity,
    triggered_rules,
    aml_score,
    total_btc,
    total_jpy,
    fee_rate_sat_vb,
    vin_count,
    vout_count
FROM crypto_aml_db.transactions
WHERE {where_sql}
ORDER BY {order_clause}
LIMIT {final_limit};"""
