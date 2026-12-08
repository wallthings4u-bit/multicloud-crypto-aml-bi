# 🚨 マルチクラウド暗号資産 AML リアルタイム監視・分析基盤

Bitcoin ネットワーク（mempool.space）の未確認トランザクションをリアルタイムに収集し、マネーロンダリング（AML）疑い取引の自動検知・クラウド間データ同期・可視化までを一貫して行うマルチクラウドデータ基盤です。

---

## 🏗 システム全体構成

AWS でリアルタイム収集・検知・データレイク化を行い、Azure へ自動同期したうえで **Power BI（日次集計分析）** と **Streamlit（リアルタイム監視フィード）** の2軸で可視化します。

```text
[mempool.space API]
       │ (定期収集)
       ▼
┌─────────────────────────────────────────────────────────┐
│ AWS (ap-northeast-1 / Terraform 管理)                    │
│  EventBridge ──▶ Lambda (Python / AMLルール判定)         │
│                     ├──▶ Amazon S3 (Parquet 保存)        │
│                     └──▶ Amazon SNS (高リスク即時通知)    │
└─────────────────────┬───────────────────────────────────┘
                      │ (5分間隔で差分同期 / Managed Identity)
                      ▼
┌─────────────────────────────────────────────────────────┐
│ Azure (japanwest / Terraform 管理)                       │
│  Azure Functions (Python) ──▶ Blob Storage (Parquet)    │
└─────────────────────┬───────────────────────────────────┘
                      │
          ┌───────────┴───────────┐
          ▼                       ▼
  [Power BI レポート]     [Streamlit ダッシュボード]
  日次トレンド・集計分析    30秒自動更新・リアルタイム監視
```

---

## 🔍 搭載している 5 つの AML 検知ルール

収集したトランザクションに対し、以下のルールでリスクスコアを算出し、`HIGH` / `MEDIUM` / `LOW` を自動判定します。

| ルールID | 検知名称 | 判定条件 | 加算スコア |
| :--- | :--- | :--- | :---: |
| **AML-001** | `HighValue`（高額送金） | 取引額が 3億円以上、または 30.0 BTC 以上の大口移動 | +50 |
| **AML-002** | `Smurfing`（小口分散送金） | 入力 2 以下から出力 10 以上へ同時送金するばら撒き手口 | +40 |
| **AML-003** | `FanIn`（資金集約） | 入力 10 以上から出力 2 以下へ資金を 1 箇所にまとめる手口 | +40 |
| **AML-004** | `HighFeeRate`（異常高手数料） | 100 sat/vB 超の異常に高い手数料による急ぎの資金移動 | +30 |
| **AML-005** | `RoundAmount`（Structuring疑い） | 100万円以上かつ 0.1 BTC 単位で綺麗に割り切れる送金 | +25 |

---

## 🚀 クイックスタート（ローカルでのダッシュボード起動方法）

本リポジトリの Streamlit ダッシュボードは **デモモードを内蔵** しています。
Azure の接続設定を行わなくても、クローンしてそのまま起動するだけでサンプルデータによるリアルタイム監視画面・検知ルール連動機能を確認できます。

### 1. リポジトリのクローン
```bash
git clone https://github.com/wallthings4u-bit/multicloud-crypto-aml-bi.git
cd multicloud-crypto-aml-bi
```

### 2. Python 仮想環境の作成と有効化
```bash
python3 -m venv .venv
source .venv/bin/activate  # Windows (PowerShell) の場合: .venv\Scripts\Activate.ps1
```

### 3. 依存ライブラリのインストール
```bash
pip install -r src/streamlit_dashboard/requirements.txt
```

### 4. ダッシュボードの起動
```bash
streamlit run src/streamlit_dashboard/dashboard_app.py
```

起動後、ブラウザで **`http://localhost:8501`** にアクセスするとダッシュボードが表示されます。
* 画面上部のフィルタでリスクレベルや検知有無を絞り込めます。
* テーブル内の行をクリックすると、画面下部の **「検知条件ガイド」** に該当ルールの詳細が連動して表示されます。

---

## 🔌 実データ（Azure Blob Storage）に接続する場合

ご自身の Azure 環境のデータを読み込む場合は、環境変数 `AZURE_STORAGE_CONNECTION_STRING` を設定してから起動してください。

```bash
export AZURE_STORAGE_CONNECTION_STRING="DefaultEndpointsProtocol=https;AccountName=...;AccountKey=...;EndpointSuffix=core.windows.net"
streamlit run src/streamlit_dashboard/dashboard_app.py
```

---

## 📂 ディレクトリ構成

```text
multicloud-crypto-aml-bi/
├── .github/workflows/          # GitHub Actions (src/ 配下の自動Lint・デモモード検証CI)
├── powerbi/                    # Power BI 日次監視レポート (.pbix)
├── src/
│   ├── aws_collector/          # AWS Lambda: mempool.space 収集・AML判定・Parquet出力
│   ├── azure_sync/             # Azure Functions: S3 ➔ Blob Storage 差分同期
│   └── streamlit_dashboard/    # Streamlit: リアルタイム監視ダッシュボード（デモモード対応）
└── terraform/
    ├── aws/                    # AWS インフラ定義 (Lambda, S3, EventBridge, SNS, IAM)
    └── azure/                  # Azure インフラ定義 (Functions, Blob Storage, Managed Identity)
```

---

## 🛠 使用技術スタック

* **言語**: Python 3.11 / 3.12
* **クラウド (AWS)**: Lambda, S3, EventBridge, SNS, IAM
* **クラウド (Azure)**: Azure Functions, Blob Storage, Managed Identity
* **IaC / CI**: Terraform, GitHub Actions (Ruff)
* **BI / 可視化**: Power BI Desktop, Streamlit, Pandas, PyArrow
