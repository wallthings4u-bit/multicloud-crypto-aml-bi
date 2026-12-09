#現在設定されているAWSリージョン名を取得
data "aws_region" "current" {}

# Athenaクエリ実行用のワークグループ（スキャン上限100MB制限・結果保存先設定）
resource "aws_athena_workgroup" "aml_workgroup" {
  name          = "crypto-aml-workgroup"
  description   = "Workgroup for Crypto AML ad-hoc investigation and Streamlit queries"
  force_destroy = true

  configuration {
    enforce_workgroup_configuration    = true
    publish_cloudwatch_metrics_enabled = true
    bytes_scanned_cutoff_per_query     = 104857600 # 100MB スキャン上限

    result_configuration {
      output_location = "s3://${aws_s3_bucket.aml_datalake.bucket}/athena-results/"
      encryption_configuration {
        encryption_option = "SSE_S3"
      }
    }
  }
}

# Streamlitや調査担当者がAthena・Glue・S3を利用するためのIAMポリシー
resource "aws_iam_policy" "athena_investigator" {
  name        = "crypto-aml-athena-investigator-policy"
  description = "Allows running Athena queries on crypto_aml_db and accessing S3 data/results"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "athena:StartQueryExecution",
          "athena:GetQueryExecution",
          "athena:GetQueryResults",
          "athena:StopQueryExecution",
          "athena:GetWorkGroup"
        ]
        Resource = [
          aws_athena_workgroup.aml_workgroup.arn
        ]
      },
      {
        Effect = "Allow"
        Action = [
          "glue:GetDatabase",
          "glue:GetTable",
          "glue:GetTables",
          "glue:GetPartitions"
        ]
        Resource = [
          "arn:aws:glue:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:catalog",
          aws_glue_catalog_database.aml_db.arn,
          aws_glue_catalog_table.transactions.arn
        ]
      },
      {
        Effect = "Allow"
        Action = [
          "s3:GetObject",
          "s3:ListBucket",
          "s3:GetBucketLocation"
        ]
        Resource = [
          aws_s3_bucket.aml_datalake.arn,
          "${aws_s3_bucket.aml_datalake.arn}/transactions/*"
        ]
      },
      {
        Effect = "Allow"
        Action = [
          "s3:PutObject",
          "s3:GetObject",
          "s3:AbortMultipartUpload"
        ]
        Resource = [
          "${aws_s3_bucket.aml_datalake.arn}/athena-results/*"
        ]
      }
    ]
  })
}

# Streamlit側で参照するためのAthenaワークグループ名出力
output "athena_workgroup_name" {
  value = aws_athena_workgroup.aml_workgroup.name
}
