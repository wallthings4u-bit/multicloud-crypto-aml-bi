import streamlit as st
from athena_loader import run_athena_query
from athena_sql_builder import (
    AMOUNT_OPTIONS,
    FEE_RATE_OPTIONS,
    IO_COUNT_OPTIONS,
    PERIOD_OPTIONS,
    RULE_FILTER_OPTIONS,
    SORT_OPTIONS,
    build_search_sql,
)
from athena_ui_components import render_mode_banner, render_search_results, render_sidebar

# ==============================================================================
# ページ基本設定
# ==============================================================================
st.set_page_config(
    page_title="暗号資産 AML ルール探索・ログ検索（Amazon Athena）",
    page_icon="🔍",
    layout="wide",
)

# ==============================================================================
# 関数1: メイン画面の制御およびエントリーポイント
# ==============================================================================
# 業務担当者向けの条件探索UI・自動SQL表示・検索実行・結果表示を制御する
def main() -> None:
    st.title("🔍 暗号資産 AML ログ探索・新ルール検証（Amazon Athena）")
    st.caption("業務担当者がログの傾向（金額・手数料・入出力数）を探索し、新たなAML検知ルールのしきい値を検討するための検索画面です。")

    force_demo = render_sidebar()
    banner_placeholder = st.empty()

    # 上段：左に「探索条件パネル」、右に「自動変換されたSQL」を並べて常時表示
    col_left, col_right = st.columns([1.25, 1.0])

    with col_left:
        with st.container(border=True):
            st.subheader("🎯 1. 探索条件の指定（新ルールしきい値検証）")
            c1, c2 = st.columns(2)
            with c1:
                period_label = st.selectbox("期間（遡り時間）", options=list(PERIOD_OPTIONS.keys()), index=2)
                rule_label = st.selectbox("検知ルール状態", options=list(RULE_FILTER_OPTIONS.keys()), index=0)
                amount_label = st.selectbox("送金額の下限", options=list(AMOUNT_OPTIONS.keys()), index=0)
                min_vin_label = st.selectbox("入力数（vin）の下限", options=list(IO_COUNT_OPTIONS.keys()), index=0)
            with c2:
                sort_label = st.selectbox("並び順 / Top抽出", options=list(SORT_OPTIONS.keys()), index=1)
                severities = st.multiselect(
                    "リスクレベル",
                    options=["HIGH", "MEDIUM", "LOW"],
                    default=["HIGH", "MEDIUM", "LOW"],
                    format_func=lambda x: {"HIGH": "HIGH（高）", "MEDIUM": "MEDIUM（中）", "LOW": "LOW（低）"}[x],
                )
                fee_rate_label = st.selectbox("手数料率（sat/vB）の下限", options=list(FEE_RATE_OPTIONS.keys()), index=0)
                min_vout_label = st.selectbox("出力数（vout）の下限", options=list(IO_COUNT_OPTIONS.keys()), index=0)

            c3, c4 = st.columns([2, 1])
            with c3:
                txid_keyword = st.text_input("トランザクションID（部分一致）", placeholder="例: 8f3a9c...")
            with c4:
                is_top10 = SORT_OPTIONS[sort_label][1] == 10
                limit_rows = st.selectbox(
                    "最大取得件数",
                    options=[10, 50, 100, 300],
                    index=0 if is_top10 else 2,
                    disabled=is_top10,
                )

    # 入力条件からSQLをリアルタイム自動生成
    generated_sql = build_search_sql(
        period_label=period_label,
        sort_label=sort_label,
        severities=severities,
        rule_label=rule_label,
        amount_label=amount_label,
        fee_rate_label=fee_rate_label,
        min_vin_label=min_vin_label,
        min_vout_label=min_vout_label,
        txid_keyword=txid_keyword,
        limit_rows=limit_rows,
    )

    with col_right:
        with st.container(border=True):
            header_col, edit_col = st.columns([2.5, 1])
            with header_col:
                st.subheader("🛠️ 2. 自動変換されたSQL")
            with edit_col:
                allow_edit = st.checkbox("SQLを直接編集", value=False)

            if allow_edit:
                target_sql = st.text_area("実行SQLエディタ", value=generated_sql, height=310, label_visibility="collapsed")
            else:
                st.code(generated_sql, language="sql")
                target_sql = generated_sql

    search_clicked = st.button("🔍 この条件（SQL）で検索を実行する", type="primary", use_container_width=True)

    if search_clicked or "athena_search_result" not in st.session_state:
        try:
            with st.spinner("S3データレイクを検索中..."):
                df_res, meta = run_athena_query(target_sql, force_demo=force_demo)
                st.session_state["athena_search_result"] = (df_res, meta)
        except Exception as e:  # noqa: BLE001
            st.error(f"検索エラー: {e}")
            return

    df_res, meta = st.session_state["athena_search_result"]

    # 実際のクエリ実行結果（meta["is_demo"]）に基づいて上段バナーを描画するため上下が必ず一致する
    with banner_placeholder.container():
        render_mode_banner(is_demo=meta["is_demo"])

    st.divider()
    render_search_results(df_res, meta)

if __name__ == "__main__":
    main()
