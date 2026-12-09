from datetime import datetime, timedelta, timezone

import pandas as pd
import streamlit as st
from athena_loader import RULE_MASTER, is_aws_available

# ==============================================================================
# 初期設定・表示用カラム定義
# ==============================================================================
JST = timezone(timedelta(hours=9))

# 英語カラム名から日本語表示名への変換マップ
DISPLAY_COLUMN_MAP = {
    "txid": "ID（トランザクションID）",
    "detected_at_jst": "検知日時",
    "severity": "リスクレベル",
    "triggered_rules": "ルール名",
    "aml_score": "スコア",
    "total_btc": "送金額（BTC）",
    "total_jpy": "送金額（円）",
    "fee_rate_sat_vb": "手数料率（sat/vB）",
    "vin_count": "入力数",
    "vout_count": "出力数",
}

# ==============================================================================
# 関数1: サイドバー（接続モード切替）を描画する
# ==============================================================================
# デモモード強制フラグを返す
def render_sidebar() -> bool:
    aws_ready = is_aws_available()
    with st.sidebar:
        st.header("⚙️ 接続モード設定")
        force_demo = st.toggle(
            "デモモード（ローカルDuckDB）",
            value=not aws_ready,
            help="AWS認証情報がない場合やコストゼロで動作を試したい場合に有効にします。",
        )
        if force_demo:
            st.info("💡 **デモモード中**: サンプル履歴データ200件から検索します。")
        else:
            st.success("☁️ **AWS Athena 接続試行**: `crypto-aml-workgroup`（未構築時は自動デモ切替）")
    return force_demo

# ==============================================================================
# 関数2: 実際の検索結果（meta）に基づいた「テスト用 / 本番用」識別バナーを表示する
# ==============================================================================
# クエリ実行後の meta["is_demo"] を参照するため、下段メトリクスと表示が必ず一致する
def render_mode_banner(is_demo: bool) -> None:
    if is_demo:
        st.warning(
            "🧪 **【テスト用ダミーデータ（デモモード）】** "
            "ローカルのサンプル履歴データ（200件）を検索しています。（本番Athena未接続またはデモON）"
        )
    else:
        st.success(
            "☁️ **【本番環境（AWS S3 Data Lake / Amazon Athena）】** "
            "本番S3バケットに蓄積された実際の暗号資産トランザクション履歴を検索しています。"
        )

# ==============================================================================
# 関数3: リスクレベルに応じた背景色を返す（テーブル強調表示用）
# ==============================================================================
# HIGH / MEDIUM / LOW に応じてセルの背景色と文字色を指定する
def highlight_severity(val: str) -> str:
    colors = {
        "HIGH": "background-color: #ffcccc; color: #990000; font-weight: bold;",
        "MEDIUM": "background-color: #fff0cc; color: #995500; font-weight: bold;",
        "LOW": "background-color: #eef4ff; color: #1a4d99;",
    }
    return colors.get(str(val), "")

# ==============================================================================
# 関数4: 検索統計・CSV出力・結果テーブル・ルールガイドをまとめて描画する
# ==============================================================================
# 検索結果DataFrameとメタデータを受け取り、下段の結果エリア全体を表示する
def render_search_results(df_res: pd.DataFrame, meta: dict) -> None:
    # 1. 検索統計メトリクス（文字が見切れないよう簡潔なラベルに設定）
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("該当件数", f"{len(df_res):,} 件")
    m2.metric("S3スキャン量", f"{meta['data_scanned_kb']} KB")
    m3.metric("検索時間", f"{meta['execution_time_ms']} ms")
    m4.metric("データ種別", "🧪 テスト用" if meta["is_demo"] else "☁️ 本番AWS")

    if df_res.empty:
        st.warning("指定された条件に一致する取引履歴は見つかりませんでした。期間を広げるか条件を変更して再検索してください。")
        return

    # 2. CSVダウンロードボタン
    df_display = df_res.rename(columns=DISPLAY_COLUMN_MAP)
    csv_bytes = df_display.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        label="📥 検索結果をCSVダウンロード",
        data=csv_bytes,
        file_name=f"aml_search_{datetime.now(JST).strftime('%Y%m%d_%H%M%S')}.csv",
        mime="text/csv",
    )

    # 3. 検索結果テーブル
    styled = df_display.style.map(highlight_severity, subset=["リスクレベル"])
    event = st.dataframe(
        styled,
        use_container_width=True,
        hide_index=True,
        height=440,
        on_select="rerun",
        selection_mode="single-row",
        column_config={
            "送金額（円）": st.column_config.NumberColumn(format="¥%,.0f"),
            "送金額（BTC）": st.column_config.NumberColumn(format="%.6f"),
            "手数料率（sat/vB）": st.column_config.NumberColumn(format="%.1f"),
        },
    )

    # 4. 行クリック連動の検知条件ガイド
    st.subheader("📖 検知条件ガイド（上の表で行をクリックすると連動します）")
    selected_rows = event.selection.rows
    if not selected_rows:
        st.info("👆 検索結果の行をクリックすると、該当するルールの詳細条件が表示されます。")
        return

    rules_str = str(df_res.iloc[selected_rows[0]]["triggered_rules"])
    for rule in [r.strip() for r in rules_str.split(",") if r.strip()]:
        desc = RULE_MASTER.get(rule)
        if desc:
            st.success(f"**{rule}** ： {desc}")
        else:
            st.warning(f"**{rule}** ： 該当するルール定義がありません（正常取引または未定義ルール）")
