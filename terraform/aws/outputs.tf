#出力値まとめ
# ==============================================================================
# 出力値（Azure連携設定で使用するS3バケット名など）
# ==============================================================================

output "s3_bucket_name" {
  description = "Created S3 bucket name for AML Parquet datalake"
  value       = aws_s3_bucket.aml_datalake.bucket
}

