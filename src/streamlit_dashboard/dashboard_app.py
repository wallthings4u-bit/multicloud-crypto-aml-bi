import pandas as pd
import streamlit as st

from data_loader import RULE_MASTER, load_latest_transactions

# ページ基本設定（ワイドレイアウト）
st.set_page_config(
    page_title="暗号資産 AML リアルタイム監視",
    page_icon="🚨",
    layout="wide",
)

# リスクレベルに応じた背景色を返す（テーブル強調表示用）
def highlight_severity(val: str) -> str:
    colors = {
        "HIGH": "background-color: #ffcccc; color: #990000; font-weight: bold;",
        "MEDIUM": "background-color: #fff0cc; color: #995500; font-weight: bold;",
        "LOW": "background-color: #eef4ff; color: #1a4d99;",
    }
    return colors.get(val, "")

# リアルタイム監視テーブルを描画し、選択された行のインデックスを返す
def render_realtime_table(df: pd.DataFrame, max_rows: int) -> tuple[pd.DataFrame, list[int]]:
    display_cols = [
        "検知日時",
        "リスクレベル",
        "検知ルール",
        "送金総額（円）",
        "手数料総額（sats）",
        "手数料率（sat/vB）",
        "入力数",
        "出力数",
        "トランザクションID",
    ]
    display_df = (
        df.sort_values("検知日時", ascending=False)
        .head(max_rows)[display_cols]
        .reset_index(drop=True)
    )

    styled_df = display_df.style.map(highlight_severity, subset=["リスクレベル"])

    event = st.dataframe(
        styled_df,
        use_container_width=True,
        hide_index=True,
        height=520,
        on_select="rerun",
        selection_mode="single-row",
        column_config={
            "検知日時": st.column_config.DatetimeColumn(format="YYYY-MM-DD HH:mm:ss"),
            "送金総額（円）": st.column_config.NumberColumn(format="¥%,.0f"),
            "手数料総額（sats）": st.column_config.NumberColumn(format="%,d"),
            "手数料率（sat/vB）": st.column_config.NumberColumn(format="%.1f"),
            "入力数": st.column_config.NumberColumn(format="%d"),
            "出力数": st.column_config.NumberColumn(format="%d"),
        },
    )
    return display_df, event.selection.rows

# 選択された行の検知ルールに対応する「検知条件」を下段の解説カードに表示
def render_rule_detail(display_df: pd.DataFrame, selected_rows: list[int]) -> None:
    st.subheader("📖 検知条件ガイド（上の表で行をクリックすると連動します）")

    if not selected_rows:
        st.info("👆 上の表から気になる取引の行をクリックすると、該当する検知ルールの詳細条件がここに表示されます。")
        return

    row = display_df.iloc[selected_rows[0]]
    rules_str = str(row["検知ルール"])
    rules = [r.strip() for r in rules_str.split(",") if r.strip()]

    for rule in rules:
        desc = RULE_MASTER.get(rule)
        if desc:
            st.success(f"**{rule}** ： {desc}")
        else:
            st.warning(f"**{rule}** ： 該当するルール定義がありません（正常取引または未定義ルール）")

# 30秒ごとに部分自動更新する監視セクション
@st.fragment(run_every="30s")
def render_live_monitor(selected_severity: list[str], only_alerts: bool, max_rows: int) -> None:
    df_raw, is_demo = load_latest_transactions(max_files=20)
    if is_demo:
        st.info("💡 **デモモードで動作中**：`AZURE_STORAGE_CONNECTION_STRING` が未設定のため、サンプルの監視データを表示しています。")

    if df_raw.empty:
        st.warning("表示できる取引データがありません。")
        return

    df_filtered = df_raw[df_raw["リスクレベル"].isin(selected_severity)].copy()
    if only_alerts:
        df_filtered = df_filtered[df_filtered["検知ルール"] != "NONE"]

    st.markdown(f"**表示件数:** {min(len(df_filtered), max_rows)} 件（対象合計 {len(df_filtered):,} 件）")

    # 上段：リアルタイム監視テーブル（行クリックで選択可能）
    display_df, selected_rows = render_realtime_table(df_filtered, max_rows=max_rows)

    # 下段：クリックした行の検知ルール条件を表示
    render_rule_detail(display_df, selected_rows)

# メイン画面の制御およびエントリーポイント
def main() -> None:
    st.title("🚨 暗号資産 AML リアルタイム監視フィード")
    st.caption("Azure Blob Storage (stmulticloudamldeuy47 / aml-transactions) | 30秒自動更新")

    # 上部コントロールバー（絞り込み条件）
    col1, col2, col3, col4 = st.columns([2, 2, 1, 1])
    with col1:
        selected_severity = st.multiselect(
            "リスクレベル",
            options=["HIGH", "MEDIUM", "LOW"],
            default=["HIGH", "MEDIUM", "LOW"],
        )
    with col2:
        only_alerts = st.checkbox("AMLルール検知のみ表示（NONE を除外）", value=True)
    with col3:
        max_rows = st.selectbox("表示件数", options=[20, 50, 100, 200], index=1)
    with col4:
        st.write("")
        if st.button("🔄 今すぐ更新", use_container_width=True):
            st.cache_data.clear()
            st.rerun()

    render_live_monitor(selected_severity, only_alerts, max_rows)

if __name__ == "__main__":
    main()
