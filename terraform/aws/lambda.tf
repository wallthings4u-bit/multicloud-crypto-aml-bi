#Lambda関数
# ==============================================================================
# 1. Lambda 関数のソースコード（ZIPパッケージ化）
# ==============================================================================

# Pythonコードを自動でZIP圧縮してデプロイ用アーカイブを作成
data "archive_file" "lambda_zip" {
  type        = "zip"
  source_file = "${path.module}/../../src/aws_collector/lambda_function.py"
  output_path = "${path.module}/lambda_function.zip"
}

# ==============================================================================
# 2. AWS Lambda 関数本体（Mempool収集・JPY換算・AML検知）
# ==============================================================================

resource "aws_lambda_function" "aml_collector" {
  filename         = data.archive_file.lambda_zip.output_path
  function_name    = "crypto-aml-collector"
  role             = aws_iam_role.lambda_role.arn
  handler          = "lambda_function.lambda_handler"
  runtime          = "python3.12"
  source_code_hash = data.archive_file.lambda_zip.output_base64sha256
  timeout          = 30
  memory_size      = 256

  # Parquet出力用の pyarrow を利用するため、AWS公式マネージドレイヤーを付与
  layers = ["arn:aws:lambda:ap-northeast-1:336392948345:layer:AWSSDKPandas-Python312:13"]

  # Pythonコード内で参照する環境変数
  environment {
    variables = {
      BUCKET_NAME   = aws_s3_bucket.aml_datalake.bucket
      SNS_TOPIC_ARN = aws_sns_topic.aml_alerts.arn
    }
  }
}