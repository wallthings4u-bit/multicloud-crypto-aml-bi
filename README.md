# 🚨 Multi-Cloud Crypto AML Monitoring Pipeline & BI

AWS と Azure を連携させた **暗号資産（Bitcoin）のリアルタイム AML（アンチ・マネーロンダリング）検知パイプラインおよび可視化基盤** です。

`mempool.space` API から未承認トランザクションを定期収集し、5つの AML ルールによるスコアリング・Parquet 変換・高リスク即時通知（AWS）から、Azure への自動差分同期、そして **日次バッチ分析（Power BI）** と **リアルタイムライブ監視（Streamlit）** までを一気通貫で構築しています。

---

## 🏗️ システムアーキテクチャ

```text
[mempool.space API / BTC-JPY Rate API]
        │
        ▼  (Amazon EventBridge 定期トリガー)
[AWS Lambda: aws_collector]
   ├──▶ [Amazon SNS] (高リスク検知時の即時メール/アラート通知)
   └──▶ [Amazon S3]  (`transactions/` 配下に Parquet 形式で保存)
               │
               ▼  (5分おき Timer Trigger / 手動 HTTP Trigger)
[Azure Functions: azure_sync]
   │  ・AWS S3 から未取得の Parquet ファイルを差分抽出
   │  ・Managed Identity 認証でパスワードレス書き込み
   ▼
[Azure Blob Storage] (`aml-transactions` コンテナ)
   │
   ├──────────────────────────────┐
   ▼                              ▼
[Power BI Service (日次監視)]   [Streamlit Dashboard (リアルタイム監視)]
・報告日別の検知ルール集計       ・30秒自動更新ライブフィード
・リスクレベル内訳               ・リスクレベル / ルール絞り込み
・高額検知 TOP 3 レポート        ・検知条件マスタ連動表示
```

### 技術スタック・設計のポイント
* **IaC（インフラ構築）**: Terraform（`terraform/aws`, `terraform/azure`）
  * **AWS**: Lambda, S3, EventBridge, SNS, IAM（Azure同期用読み取り専用ポリシー `iam_azure_sync.tf`）
  * **Azure**: Function App, Storage Account (Blob), Managed Identity
* **データ収集・変換（AWS）**: Python, `boto3`, `pyarrow`（取得時点で列指向の Parquet 形式に圧縮・構造化）
* **マルチクラウド同期（Azure）**: Python, Azure Functions（5分間隔の `timer_trigger` と運用・検証用の `http_trigger` を併用）、`ManagedIdentityCredential` によるセキュアな Blob 操作
* **BI・可視化**:
  * **Power BI**: 日次レポート（`powerbi/暗号資産AML日次監視レポート.pbix`）
  * **Streamlit**: リアルタイム監視フィード（`src/streamlit_dashboard/`）

---

## 🔍 AML 検知ルール一覧

トランザクションの送金額（BTC / 円換算）・手数料率（sat/vB）・入出力口座数（`vin` / `vout`）からリスクスコアを算出し、`HIGH` / `MEDIUM` / `LOW` のリスクレベルを判定します。

| ルールID | 名称 | 検知条件 | 加算スコア |
| :--- | :--- | :--- | :---: |
| **AML-001:HighValue** | 高額送金 | 取引額が 3億円以上、または 30.0 BTC 以上の大口移動 | +50 |
| **AML-002:Smurfing** | 小口分散送金 | 入力（`vin`）2以下 から 出力（`vout`）10以上 へ同時送金するばら撒き手口 | +40 |
| **AML-003:FanIn** | 資金集約 | 入力（`vin`）10以上 から 出力（`vout`）2以下 へ資金を1箇所にまとめる手口 | +40 |
| **AML-004:HighFeeRate** | 異常高手数料 | 100 sat/vB 超の異常に高い手数料による急ぎの資金移動 | +30 |
| **AML-005:RoundAmount** | Structuring 疑い | 100万円以上 かつ 0.1 BTC 単位で綺麗に割り切れる送金 | +25 |

---

## 📁 ディレクトリ構成

```text
multicloud-crypto-aml-bi/
├── .github/workflows/          # CI/CD 自動デプロイ用ワークフロー
├── terraform/
│   ├── aws/                    # AWS リソース構築（Lambda, S3, EventBridge, SNS, IAM）
│   └── azure/                  # Azure リソース構築（Function App, Blob Storage, Managed Identity）
├── src/
│   ├── aws_collector/
│   │   └── lambda_function.py  # Mempool 収集・AML判定・Parquet保存・SNS通知
│   ├── azure_sync/
│   │   ├── function_app.py     # S3 → Azure Blob 差分同期（5分定期 + HTTP手動）
│   │   ├── host.json           # Azure Functions ランタイム・ログ出力設定
│   │   └── requirements.txt    # Azure Functions 用 Python 依存パッケージ一覧
│   └── streamlit_dashboard/
│       ├── dashboard_app.py    # リアルタイム監視画面・UI制御
│       ├── data_loader.py      # Azure Blob 接続・日本語カラム整形
│       └── requirements.txt    # Streamlit ダッシュボード用 Python 依存パッケージ一覧
└── powerbi/
    └── 暗号資産AML日次監視レポート.pbix  # Power BI 日次監視レポートテンプレート
```

---

## 🚀 リアルタイム監視ダッシュボード（Streamlit）の起動方法

### 1. 仮想環境の有効化と依存ライブラリのインストール
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r src/streamlit_dashboard/requirements.txt
```

### 2. Azure Storage 接続文字列の設定
```bash
export AZURE_STORAGE_CONNECTION_STRING=\$(az storage account show-connection-string --name <STORAGE_ACCOUNT_NAME> --query connectionString -o tsv)
```

### 3. ダッシュボードの起動
```bash
streamlit run src/streamlit_dashboard/dashboard_app.py
```
ブラウザで `http://localhost:8501` が開き、30秒ごとに最新の検知トランザクションが自動更新されます。
