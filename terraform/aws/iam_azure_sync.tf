# ==============================================================================
# 既存の S3 データレイクバケットの参照
# ==============================================================================
data "aws_s3_bucket" "datalake" {
  bucket = "multicloud-crypto-aml-afce8220"
}

# ==============================================================================
# Azure Functions 同期用 最小権限 IAM ユーザー
# ==============================================================================
resource "aws_iam_user" "azure_sync_user" {
  name = "user-multicloud-aml-azure-sync"

  tags = {
    Project     = "multicloud-crypto-aml-bi"
    Environment = "prod"
    ManagedBy   = "Terraform"
  }
}

resource "aws_iam_access_key" "azure_sync_key" {
  user = aws_iam_user.azure_sync_user.name
}

# ==============================================================================
# 対象 S3 バケットに対する最小権限（読み取り専用）ポリシー
# ==============================================================================
resource "aws_iam_user_policy" "azure_s3_readonly" {
  name = "policy-azure-s3-aml-readonly"
  user = aws_iam_user.azure_sync_user.name

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = "s3:ListBucket"
        Resource = data.aws_s3_bucket.datalake.arn
      },
      {
        Effect   = "Allow"
        Action   = "s3:GetObject"
        Resource = "${data.aws_s3_bucket.datalake.arn}/transactions/*"
      }
    ]
  })
}

# ==============================================================================
# Azure Functions の環境変数へ設定する認証情報の出力
# ==============================================================================
output "azure_sync_aws_access_key_id" {
  description = "Azure Functions から使用する AWS アクセスキー ID"
  value       = aws_iam_access_key.azure_sync_key.id
  sensitive   = true
}

output "azure_sync_aws_secret_access_key" {
  description = "Azure Functions から使用する AWS シークレットアクセスキー"
  value       = aws_iam_access_key.azure_sync_key.secret
  sensitive   = true
}
