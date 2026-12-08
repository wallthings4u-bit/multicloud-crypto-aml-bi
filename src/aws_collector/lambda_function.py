import io
import json
import os
import urllib.request
from datetime import datetime, timedelta, timezone

import boto3
import pyarrow as pa
import pyarrow.parquet as pq

# ==============================================================================
# 初期設定・環境変数読み込み
# ==============================================================================
s3 = boto3.client("s3")
sns = boto3.client("sns")

BUCKET_NAME = os.environ["BUCKET_NAME"]
SNS_TOPIC_ARN = os.environ["SNS_TOPIC_ARN"]

JST = timezone(timedelta(hours=9))
MEMPOOL_HOST = "mempool" + ".space"


# ==============================================================================
# 関数1: 指定URLからJSONデータを取得する
# ==============================================================================
def fetch_json(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": "CryptoAML-Monitor/1.0"})
    with urllib.request.urlopen(req, timeout=10) as res:
        return json.loads(res.read().decode("utf-8"))


# ==============================================================================
# 関数2: 取引データを5つのAMLルールで採点・リスク判定する
# ==============================================================================
def evaluate_aml(tx: dict, btc_jpy: float) -> dict:
    vout_list = tx.get("vout", [])
    vin_list = tx.get("vin", [])

    # 送金額の計算（最小単位 satoshi → BTC → 日本円へ換算）
    total_sats = sum(o.get("value", 0) for o in vout_list)
    total_btc = total_sats / 1e8
    total_jpy = total_btc * btc_jpy

    # 手数料率（sat/vB）の計算（急ぎの資金逃避を検知するため）
    fee_sats = tx.get("fee", 0)
    weight = tx.get("weight", 1)
    vsize = max(weight / 4.0, 1.0)
    fee_rate = fee_sats / vsize

    # 送金元（vin）と送金先（vout）の口座数
    vin_count = len(vin_list)
    vout_count = len(vout_list)

    rules_triggered = []
    score = 0

    # AML-001: 高額送金 (3億円超 または 30.0 BTC以上)
    if total_jpy >= 300_000_000 or total_btc >= 30.0:
        rules_triggered.append("AML-001:HighValue")
        score += 50

    # AML-002: Smurfing / 小口分散送金 (入力<=2 かつ 出力>=10)
    if vin_count <= 2 and vout_count >= 10:
        rules_triggered.append("AML-002:Smurfing")
        score += 40

    # AML-003: Fan-in / 多口座からの資金集約 (入力>=10 かつ 出力<=2)
    if vin_count >= 10 and vout_count <= 2:
        rules_triggered.append("AML-003:FanIn")
        score += 40

    # AML-004: 異常高手数料 (100 sat/vB超の急ぎ資金移動)
    if fee_rate > 100.0:
        rules_triggered.append("AML-004:HighFeeRate")
        score += 30

    # AML-005: Structuring疑い (100万円以上 かつ 0.1 BTC単位の割り切れる高額送金)
    if total_jpy >= 1_000_000 and total_sats % 10_000_000 == 0:
        rules_triggered.append("AML-005:RoundAmount")
        score += 25

    # 合計スコアからリスク重要度（HIGH / MEDIUM / LOW）を決定
    if score >= 50:
        severity = "HIGH"
    elif score >= 25:
        severity = "MEDIUM"
    else:
        severity = "LOW"

    return {
        "txid": tx["txid"],
        "total_btc": round(total_btc, 8),
        "total_jpy": round(total_jpy, 2),
        "btc_jpy_rate": btc_jpy,
        "fee_sats": fee_sats,
        "fee_rate_sat_vb": round(fee_rate, 2),
        "vin_count": vin_count,
        "vout_count": vout_count,
        "aml_score": score,
        "severity": severity,
        "triggered_rules": ",".join(rules_triggered) if rules_triggered else "NONE",
    }


# ==============================================================================
# 関数3: Lambdaメイン処理（取得 → AML判定 → Parquet保存 → SNS通知）
# ==============================================================================
def lambda_handler(event, context):
    now_jst = datetime.now(JST)
    api_base = f"https://{MEMPOOL_HOST}/api"

    # 1. 現在のビットコイン日本円レートと、直近の未承認トランザクション一覧を取得
    prices = fetch_json(f"{api_base}/v1/prices")
    btc_jpy = float(prices["JPY"])

    recent_txs = fetch_json(f"{api_base}/mempool/recent")
    target_txids = [tx["txid"] for tx in recent_txs[:10]]

    records = []
    high_alerts = []

    # 2. 取得した10件それぞれの詳細を取得し、AML判定を実行
    for txid in target_txids:
        try:
            tx_detail = fetch_json(f"{api_base}/tx/{txid}")
            result = evaluate_aml(tx_detail, btc_jpy)
            result["detected_at_jst"] = now_jst.isoformat()
            records.append(result)

            if result["severity"] == "HIGH":
                high_alerts.append(result)
        except Exception as e:  # noqa: BLE001
            print(f"Error processing {txid}: {e}")

    if not records:
        return {"statusCode": 200, "body": "No records processed"}

    # 3. 判定結果をParquet形式（Snappy圧縮）に変換し、日付パーティション付きでS3へアップロード
    table = pa.Table.from_pylist(records)
    buf = io.BytesIO()
    pq.write_table(table, buf, compression="snappy")

    s3_key = (
        f"transactions/year={now_jst.strftime('%Y')}/"
        f"month={now_jst.strftime('%m')}/"
        f"day={now_jst.strftime('%d')}/"
        f"tx_{now_jst.strftime('%Y%m%d_%H%M%S')}.parquet"
    )
    s3.put_object(Bucket=BUCKET_NAME, Key=s3_key, Body=buf.getvalue())

    # 4. HIGHリスク取引が1件以上あれば、SNS経由で即時メール通知を送信
    if high_alerts:
        lines = [f"【AML HIGH ALERT】検知時刻: {now_jst.strftime('%Y-%m-%d %H:%M:%S')} JST\n"]
        for a in high_alerts:
            lines.append(
                f"- TXID: {a['txid']}\n"
                f"  金額: ¥{a['total_jpy']:,.0f} ({a['total_btc']} BTC)\n"
                f"  検知ルール: {a['triggered_rules']} (Score: {a['aml_score']})\n"
                f"  URL: https://{MEMPOOL_HOST}/tx/{a['txid']}\n"
            )
        sns.publish(
            TopicArn=SNS_TOPIC_ARN,
            Subject=f"[Crypto AML Alert] {len(high_alerts)}件のHIGHリスク取引を検知",
            Message="\n".join(lines),
        )

    return {
        "statusCode": 200,
        "processed": len(records),
        "high_alerts": len(high_alerts),
        "s3_key": s3_key,
    }
