# 🛡️ マルチクラウドデータパイプライン基盤

AWS と Azure を組み合わせたマルチクラウド構成によるデータ処理・可視化基盤です。
仮想通貨取引の疑わしい取引の自動検知から、アラート通知、BIツール・Webダッシュボードによる可視化までを一貫して提供します。

> **💡 開発背景（実務知見からの低コスト代替設計）**
> オンラインバンキングの不正取引検知において、商用SIEM（Splunk）のSPLによるルール検知およびダッシュボード構築・運用を行っていた実務経験をベースに設計しています。
> データ量に応じてライセンス費用が高騰しやすい商用基盤の課題を解決するため、同等の「収集・蓄積・ルール検知・スコアリング・即時通知・可視化」のパイプラインを、AWS × Azure のサーバーレス構成（従量課金）によって低コストかつ柔軟に拡張できるアーキテクチャとして再構築しました。

---
## 1. ワークフロー

```mermaid
flowchart LR
EB["⏰ EventBridge"] --> Lambda["⚡ AWS Lambda"]
Lambda --> S3[("🪣 Amazon S3")]
Lambda --> SNS["🔔 Amazon SNS"]
S3 <-->|データ取得| Func["⚙️ Azure Functions"]
Func -->|データ入力| Storage[("🗄️ Azure Storage")]
Storage --> PBI["📊 Power BI"]
Storage --> St["📈 Streamlit"]

classDef aws fill:#FF9900,stroke:#232F3E,stroke-width:2px,color:#000000
classDef azure fill:#0078d4,stroke:#232F3E,stroke-width:2px,color:#000000
classDef pbi fill:#F2c811,stroke:#232F3E,stroke-width:2px,color:#000000
classDef st fill:#FF4B4B,stroke:#232F3E,stroke-width:2px,color:#000000
class EB,Lambda,S3,SNS aws
class Func,Storage azure
class PBI pbi
class St st
linkStyle 0,1,2 stroke:#FBBF24,stroke-width:3px
linkStyle 3,4,5,6 stroke:#38BDF8,stroke-width:3px
```

処理の流れ（動作順）

1. 定期実行・データ収集（EventBridge → AWS Lambda）
Amazon EventBridge のスケジュール実行をトリガーに AWS Lambda が起動し、仮想通貨の取引データを収集および一次検知を実行します。
2. データ蓄積・即時アラート通知（Lambda → Amazon S3 / SNS）
収集・加工した取引データをデータレイクである Amazon S3 に保存します。疑わしい取引（高リスク判定）を検知した場合は、Amazon SNS を通じて即時アラート通知を送信します。
3. クラウド横断のデータ取得・高度分析（S3 ← Azure Functions）
Azure Functions が定期実行され、専用IAM権限（iam_azure_sync.tf）を通じて AWS S3 から最新の取引データを取得し、AML検知ルールに基づく分析・集計処理を行います。
4. 分析結果の格納（Azure Functions → Azure Storage）
分析・スコアリングが完了したデータを、可視化用のデータソースとして Azure Storage へ格納します。
5. BIレポート・Webアプリでの可視化（Azure Storage → Power BI / Streamlit）
Azure Storage に格納されたデータを読み込み、経営・コンプライアンス報告用の Power BI レポートと、現場アナリストが詳細調査を行う Streamlit ダッシュボードの双方で可視化します。

## 📊 ダッシュボード画面イメージ

### Streamlit リアルタイム監視ダッシュボード
![Streamlit リアルタイム監視ダッシュボード](docs/images/streamlit_dashboard.png)

### Power BI 日次監視レポート
![Power BI 日次監視レポート](docs/images/powerbi_report.png)

## 2. 技術スタック
本システムで使用している主な技術・サービスの一覧です。

| カテゴリ | 採用技術 / サービス | 用途・役割 |
| :--- | :--- | :--- |
| **クラウド (AWS)** | Amazon S3, AWS Lambda, EventBridge, Amazon SNS | 取引データの保管、イベント駆動型リアルタイム検知、アラート通知 |
| **クラウド (Azure)** | Azure Functions, Azure Storage | S3からのデータ取得・高度分析処理、処理済みデータの格納 |
| **BI・可視化** | Power BI, Streamlit | 経営・コンプライアンス報告用レポート、アナリスト調査用Webアプリ |
| **IaC（インフラ構築）** | Terraform | AWS / Azure マルチクラウド環境・IAM権限・ストレージのコード管理・構築 |
| **CI・品質管理** | GitHub Actions, Ruff | `main` ブランチへのプッシュ・PRをトリガーとした、Ruff による静的解析・各コンポーネント（Lambda / Functions / Streamlit）の構文・動作確認の自動実行 |
| **プログラミング言語** | Python 3.11+ | サーバーレス関数、AML検知ロジック、ダッシュボード実装 |


## 3 💡 設計のこだわり（アーキテクチャ選定理由）
1. マルチクラウドの適材適所（AWS × Azure 連携）
リアルタイムなイベント駆動・データレイク蓄積には AWS（EventBridge / Lambda / S3 / SNS）を採用し、Microsoft 製品群との親和性が高い BI レポート（Power BI）およびバッチ集計には Azure（Functions / Storage）を組み合わせる実務的なクラウド横断構成としています。
2. 最小権限の原則に基づくクラウド間認証（DevSecOps）
Azure Functions から AWS S3 へアクセスする際、過剰な権限を与えず「対象バケットの読み取り専用権限（iam_azure_sync.tf）」のみを Terraform で切り出して定義し、セキュリティリスクを最小化しています。
3. Terraform による再現性の担保とリモートステート管理（IaC）
AWS・Azure 双方のインフラリソースおよびステート管理（backend.tf）をすべてコード化し、手作業による設定ミスや環境差異を排除しています。
4. CI による品質保証とデモモードの自動検証
GitHub Actions（ci-src.yml）により、Ruff による静的解析やランタイム別のコンパイル検証に加え、外部クラウド接続なしで画面確認できる Streamlit のデモモードが正常に動作するかを自動テストしています。

## 4. ディレクトリ構成

リポジトリの主要なフォルダおよびファイルの構成は以下の通りです。

```
.
├── .github/
│   └── workflows/
│       └── ci-src.yml                # GitHub Actions (Ruff による静的解析・各モジュールの構文/動作確認 CI)
├── powerbi/
│   └── 暗号資産AML日次監視レポート.pbix  # Power BI 日次監視レポート
├── src/
│   ├── aws_collector/
│   │   └── lambda_function.py        # AWS Lambda (取引データ収集・一次検知・S3保存・SNS通知)
│   ├── azure_sync/
│   │   ├── function_app.py           # Azure Functions (S3からのデータ取得・分析・Storage格納)
│   │   ├── host.json                 # Azure Functions ホスト設定ファイル
│   │   └── requirements.txt          # Azure Functions 用 Python 依存パッケージ定義
│   └── streamlit_dashboard/
│       ├── dashboard_app.py          # Streamlit ダッシュボード (アラート調査・可視化UI)
│       ├── data_loader.py            # Azure Storage からのデータ読み込み・整形モジュール
│       └── requirements.txt          # Streamlit アプリ用 Python 依存パッケージ定義
├── terraform/
│   ├── aws/                          # AWS インフラ定義 (IaC)
│   │   ├── backend.tf                # Terraform State のリモート管理設定 (S3)
│   │   ├── eventbridge.tf            # 定期実行スケジュール定義 (EventBridge)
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
├── .gitignore             # Git管理除外ファイル設定
└── README.md              # プロジェクト概要・アーキテクチャ・手順書
```

## 5. 🚀 使用方法

### 1. Streamlit ダッシュボードの起動（デモモード対応）

Azure Storage の接続設定がなくても、内蔵のダミーデータ（デモモード）ですぐに画面の動作確認が可能です。
実行コマンド：
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r src/streamlit_dashboard/requirements.txt
streamlit run src/streamlit_dashboard/dashboard_app.py
```
※ Windows 環境で仮想環境を有効化する場合は、2行目を .venv\Scripts\activate に置き換えてください。
※ 起動後、ブラウザで http://localhost:8501 にアクセスするとダッシュボードが表示されます。

### 2. Power BI レポートの確認

1. Windows 環境に Power BI Desktop をインストールします。
2. リポジトリ内の powerbi/暗号資産AML日次監視レポート.pbix を開きます。
3. データソース設定から Azure Storage の接続情報を指定し、「最新の情報に更新」をクリックすると最新のアラート集計が反映されます。

### 3. Terraform によるインフラ構築（IaC）

AWS および Azure の環境を構築・変更する場合は、各ディレクトリ配下で Terraform を実行します。事前に terraform.tfvars へ必要な変数（プロジェクト名や環境設定など）を記載してください。
AWS 環境の構築コマンド：
```bash
cd terraform/aws
terraform init
terraform plan
terraform apply
```
Azure 環境の構築コマンド：
```bash
cd terraform/azure
terraform init
terraform plan
terraform apply
```
