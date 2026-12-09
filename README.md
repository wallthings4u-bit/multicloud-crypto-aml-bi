# 🛡️ マルチクラウドデータパイプライン基盤

AWS と Azure を組み合わせたマルチクラウド構成による暗号資産AML（マネーロンダリング対策）検知・調査・可視化基盤です。
仮想通貨取引の疑わしい取引の自動検知・即時アラート通知から、BIツールによる経営レポート、リアルタイム監視ダッシュボード、さらに **Amazon Athena を活用した過去ログ探索・新検知ルール検証** までを一貫して提供します。

> **💡 開発背景（Splunk 運用知見からの低コスト代替・業務探索設計）**
> オンラインバンキングの不正取引検知において、商用SIEM（Splunk）のSPLによるルール検知およびダッシュボード構築・運用を行っていた実務経験をベースに設計しています。
> データ量に応じてライセンス費用が高騰しやすい商用基盤の課題を解決するため、同等のパイプラインを AWS × Azure のサーバーレス構成（従量課金）によって低コストに再構築しました。
> さらに、**SQLを書けない業務担当者でも画面上の条件選択（期間・金額・手数料率・入出力数など）からSQLを自動生成してS3履歴ログを探索し、新たなAML検知ルールのしきい値を検証できる調査画面（Splunkサーチ代替）** を備えています。

---

## 1. ワークフロー

```mermaid
flowchart LR
EB["⏰ EventBridge"] --> Lambda["⚡ AWS Lambda"]
Lambda --> S3[("🪣 Amazon S3 Parquet")]
Lambda --> MailSNS["📧 Amazon SNS"]

S3 -->|データ取得| Func["⚙️ Azure Functions"]
Func -->|データ入力| Storage[("🗄️ Azure Storage")]
Storage --> PBI["📊 Power BI"]
Storage --> StMonitor["🚨 Streamlit リアルタイム監視"]

S3 -->|スキーマ定義| Glue["📚 AWS Glue Data Catalog"]
Glue -->|テーブル定義取得| Athena["🔍 Amazon Athena SQL実行"]
Athena --> StSearch["🔎 Streamlit SQL自動生成・探索"]

classDef aws fill:#FF9900,stroke:#232F3E,stroke-width:2px,color:#000000
classDef azure fill:#0078d4,stroke:#232F3E,stroke-width:2px,color:#000000
classDef pbi fill:#10B981,stroke:#232F3E,stroke-width:2px,color:#000000
classDef st fill:#FF4B4B,stroke:#232F3E,stroke-width:2px,color:#000000
class EB,Lambda,S3,MailSNS,Glue,Athena aws
class Func,Storage azure
class PBI pbi
class StMonitor,StSearch st
```

### 処理の流れ（動作順）

1. **定期実行・データ収集（EventBridge → AWS Lambda）**
   Amazon EventBridge のスケジュール実行をトリガーに AWS Lambda が起動し、仮想通貨の取引データを収集およびAMLルールに基づく一次検知・スコアリングを実行します。
2. **データ蓄積・即時アラート通知（Lambda → Amazon S3 / SNS）**
   判定結果（検知あり・未検知 `NONE` を含む全件）を日付パーティション付きの Parquet 形式（Snappy圧縮）でデータレイクである Amazon S3 に保存します。高リスク（HIGH）取引を検知した場合は、Amazon SNS を通じて即時アラート通知を送信します。
3. **クラウド横断のデータ取得・可視化（S3 → Azure Functions → Azure Storage → Power BI / Streamlit）**
   Azure Functions が専用IAM権限（`iam_azure_sync.tf`）を通じて S3 からデータを取得し、Azure Storage へ格納します。経営・コンプライアンス報告用の **Power BI レポート** と、SOCオペレーター向けの **Streamlit リアルタイム監視画面** の双方で可視化します。
4. **S3データレイク直接検索・新ルール探索（S3 / Glue → Amazon Athena → Streamlit）**
   AWS Glue Data Catalog（Partition Projection対応）と Amazon Athena を介して S3 上の蓄積ログへ直接SQLクエリを発行します。業務担当者が画面上で「期間・金額・手数料率・入出力数・未検知（NONE）のみ」等の条件を選ぶと裏側でSQLが自動生成・実行され、既存ルールをすり抜けた怪しい取引の傾向分析や新ルールしきい値の検証を行えます。

---

## 📊 ダッシュボード画面イメージ

### Streamlit リアルタイム監視ダッシュボード（Azure Storage 連携）
![Streamlit リアルタイム監視ダッシュボード](docs/images/streamlit_dashboard.png)

### Power BI 日次監視レポート
![Power BI 日次監視レポート](docs/images/powerbi_report.png)

### Streamlit SQL自動生成・探索（AWS S3 連携）
![Streamlit SQL自動生成・探索](docs/images/athena_search_app.png)
---

## 2. 技術スタック

本システムで使用している主な技術・サービスの一覧です。

| カテゴリ | 採用技術 / サービス | 用途・役割 |
| :--- | :--- | :--- |
| **クラウド (AWS)** | Amazon S3, AWS Lambda, EventBridge, Amazon SNS, AWS Glue, Amazon Athena | Parquetデータレイク保管、リアルタイム検知・通知、カタログ定義、サーバーレスSQL検索 |
| **クラウド (Azure)** | Azure Functions, Azure Storage | S3からのデータ取得・分析処理、可視化用データの格納 |
| **BI・可視化・探索** | Power BI, Streamlit, DuckDB | 経営向けBIレポート、リアルタイム監視画面、SQL自動生成型ログ探索アプリ（デモ時はDuckDBでローカルSQL実行） |
| **IaC（インフラ構築）** | Terraform | AWS / Azure マルチクラウド環境・Glue/Athena・IAM権限・ストレージのコード管理 |
| **CI・品質管理** | GitHub Actions, Ruff | `main` ブランチへのプッシュ・PRをトリガーとした、Ruff による静的解析・各コンポーネントの構文・動作確認の自動実行 |
| **プログラミング言語** | Python 3.11+ | サーバーレス関数、AML検知ロジック、SQLビルダー、ダッシュボード実装 |

---

## 3. 💡 設計のこだわり（アーキテクチャ選定理由）

1. **「リアルタイム監視」と「過去ログ探索・新ルール検証」の明確な分離**
   SOCオペレーターが常時監視する画面（Azure Storage ベース・30秒自動更新）と、業務担当者・アナリストが過去ログの傾向を深掘りして新ルールを検討する画面（AWS S3 + Athena ベース・条件指定によるSQL自動生成）を用途別に独立させ、運用現場のワークフローに即した構成としています。
2. **クエリコスト防衛とセキュリティを両立した SQL ビルダー設計**
   `athena_sql_builder.py` にて、画面の期間選択から対象日のパーティション条件（`year` / `month` / `day`）を自動展開して S3 スキャン量を最小化するとともに、Athena ワークグループ側でも 1クエリあたり 100MB のスキャン上限を設定しています。また、検索文字列のサニタイズにより SQL インジェクションを防止しています。
3. **Partition Projection による運用レスなデータカタログ管理**
   Glue Crawler（定期課金）を使わず、Glue 外部テーブルの Partition Projection 機能を有効化することで、日次で追加される S3 パーティションをリアルタイムかつ追加コストゼロで検索可能にしています。
4. **本番（prod）とローカルデモ（dev）のモジュール分離と再現性担保**
   `athena_prod_loader.py`（本番 Athena 実行）と `athena_dev_loader.py`（サンプルデータに対する DuckDB ローカルSQL実行）を分離し、クラウド環境が未構築でもローカル環境で実クエリ動作と画面検証が完結する設計にしています。
5. **閉域運用を前提としたセキュアな実行モデル（ゼロ公開面設計）**
   AML調査コンソールは機密性の高い取引ログを扱うため、インターネットへ無防備にWeb公開せず、許可された担当者端末（ローカル環境）から最小権限IAM（`athena.tf`）を通じて直接 AWS Athena / Azure Storage を参照する閉じた運用モデルを採用しています。
---

## 4. ディレクトリ構成

リポジトリの主要なフォルダおよびファイルの構成は以下の通りです。

```text
.
├── .github/
│   └── workflows/
│       └── ci-src.yml                # GitHub Actions (Ruff による静的解析・各モジュールの構文/動作確認 CI)
├── powerbi/
│   └── 暗号資産AML日次監視レポート.pbix  # Power BI 日次監視レポート
├── sql/                              # Amazon Athena アドホック調査・集計用SQLテンプレート
│   ├── 01_high_risk_alerts.sql       # 指定日のHIGHリスク取引抽出クエリ
│   ├── 02_smurfing_fanin_analysis.sql # Smurfing / Fan-in 手口の構造分析クエリ
│   └── 03_daily_rule_summary.sql     # 日別・リスクレベル別の検知サマリー集計クエリ
├── src/
│   ├── aws_collector/
│   │   └── lambda_function.py        # AWS Lambda (取引データ収集・一次検知・Parquet S3保存・SNS通知)
│   ├── azure_sync/
│   │   ├── function_app.py           # Azure Functions (S3からのデータ取得・分析・Storage格納)
│   │   ├── host.json                 # Azure Functions ホスト設定ファイル
│   │   └── requirements.txt          # Azure Functions 用 Python 依存パッケージ定義
│   └── streamlit_dashboard/
│       ├── dashboard_app.py          # Streamlit リアルタイム監視画面 (Azure Storage 連携)
│       ├── data_loader.py            # Azure Storage 読み込み・AMLルール定義マスタ
│       ├── athena_search_app.py      # Streamlit SQL自動生成・新ルール探索画面 (Amazon Athena 連携)
│       ├── athena_sql_builder.py     # 画面条件からパーティション最適化SQLを自動生成するモジュール
│       ├── athena_ui_components.py   # 探索画面のUIパーツ・統計メトリクス・ルールガイド描画モジュール
│       ├── athena_loader.py          # 実行環境に応じて本番(prod)とデモ(dev)を切り替えるラッパー
│       ├── athena_prod_loader.py     # 本番 Amazon Athena クエリ実行・結果取得モジュール
│       ├── athena_dev_loader.py      # デモ用サンプルデータ生成・DuckDB ローカルSQL実行モジュール
│       └── requirements.txt          # Streamlit アプリ用 Python 依存パッケージ定義
├── terraform/
│   ├── aws/                          # AWS インフラ定義 (IaC)
│   │   ├── athena.tf                 # Athena ワークグループ (100MBスキャン上限)・調査用IAMポリシー定義
│   │   ├── backend.tf                # Terraform State のリモート管理設定 (S3)
│   │   ├── eventbridge.tf            # 定期実行スケジュール定義 (EventBridge)
│   │   ├── glue.tf                   # Glue Data Catalog データベース・外部テーブル定義 (Partition Projection)
│   │   ├── iam.tf                    # Lambda 実行用最小権限 IAM ロール・ポリシー
│   │   ├── iam_azure_sync.tf         # Azure Functions 連携用 S3 読み取り専用 IAM 権限
│   │   ├── lambda.tf                 # Lambda 関数・トリガー定義
│   │   ├── outputs.tf                # 構築リソースの出力値定義 (バケット名・ARN等)
│   │   ├── s3.tf                     # 取引データ格納用 S3 バケット定義
│   │   ├── sns.tf                    # 高リスク検知アラート通知用 SNS トピック定義
│   │   └── variables.tf              # AWS リソース用入力変数定義
│   └── azure/                      # Azure インフラ定義 (IaC)
│       ├── backend.tf                # Terraform State のリモート管理設定
│       ├── function.tf               # Azure Functions・App Service プラン定義
│       ├── outputs.tf                # 構築リソースの出力値定義 (接続文字列等)
│       ├── storage.tf                # 分析結果格納用 Azure Storage アカウント・コンテナ定義
│       └── variables.tf              # Azure リソース用入力変数定義
├── .gitignore                        # Git管理除外ファイル設定
└── README.md                         # プロジェクト概要・アーキテクチャ・手順書
```

---
## 5. 🚀 使用方法

### 1. Terraform によるインフラ構築（IaC）

最初に AWS および Azure のクラウド環境（S3 / Lambda / Glue / Athena / Azure Functions / Storage 等）を構築します。各ディレクトリ配下で Terraform を実行してください（事前に `terraform.tfvars` へ必要な変数を記載します）。

**AWS 環境の構築コマンド：**

```bash
cd terraform/aws
terraform init
terraform plan
terraform apply
```

**Azure 環境の構築コマンド：**

```bash
cd terraform/azure
terraform init
terraform plan
terraform apply
```

※ クラウド環境を構築せずにローカルのダミーデータだけで画面を試したい場合は、この手順をスキップして次の「2. Streamlit アプリの起動」へ進めます。

---

### 2. Streamlit アプリの起動（デモモード対応）

AWS / Azure の接続設定がなくても、内蔵のダミーデータ（デモモード）ですぐに画面の動作確認が可能です。  
各ブロック右上のコピーボタンからそのままターミナルに貼り付けて実行できます（起動後 `http://localhost:8501` で開きます）。

**① 初回セットアップ（仮想環境の作成とライブラリ導入）**

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r src/streamlit_dashboard/requirements.txt
```

※ Windows（PowerShell / コマンドプロンプト）で仮想環境を有効化する場合は、2行目を `.venv\Scripts\activate` に置き換えてください。

**② リアルタイム監視ダッシュボードの起動（Azure Storage / デモ対応）**

```bash
source .venv/bin/activate
streamlit run src/streamlit_dashboard/dashboard_app.py
```

**③ ログ探索・新ルール検証コンソールの起動（Amazon Athena / DuckDBデモ対応）**

```bash
source .venv/bin/activate
streamlit run src/streamlit_dashboard/athena_search_app.py
```

**本番データ（AWS S3 / Azure Storage）に接続して使う場合：**
- **AWS Athena 探索画面（`athena_search_app.py`）**: 上記「1. Terraform によるインフラ構築」完了後、AWS CLI の認証情報が有効な状態で起動し、左サイドバーの「デモモード（ローカルDuckDB）」を OFF に切り替えます。
- **Azure リアルタイム監視画面（`dashboard_app.py`）**: 環境変数 `AZURE_STORAGE_CONNECTION_STRING` を設定して起動すると、自動的に本番の Azure Blob Storage に接続します。

---

### 3. Power BI レポートの確認

1. Windows 環境に Power BI Desktop をインストールします。
2. リポジトリ内の `powerbi/暗号資産AML日次監視レポート.pbix` を開きます。
3. データソース設定から Azure Storage の接続情報を指定し、「最新の情報に更新」をクリックすると最新のアラート集計が反映されます。
