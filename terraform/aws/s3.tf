#データレイク用S3バケット
resource "random_id" "bucket_suffix" {
  byte_length = 4
}

resource "aws_s3_bucket" "aml_datalake" {
  bucket        = "multicloud-crypto-aml-${random_id.bucket_suffix.hex}"
  #検証・再構築時にバケット内にデータが残っていても terraform destroy で一括削除できるよう許可
  force_destroy = true
}

resource "aws_s3_bucket_public_access_block" "aml_datalake" {
  bucket                  = aws_s3_bucket.aml_datalake.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# データレイクのライフサイクル管理（AML法定保存要件対応のGlacier階層化＆一時結果の自動削除）
resource "aws_s3_bucket_lifecycle_configuration" "aml_datalake" {
  bucket = aws_s3_bucket.aml_datalake.id

  # ルール1: 取引ログ（transactions/）は90日後にGlacierへ移行し、7年（2555日）後に削除
  rule {
    id     = "archive-aml-transactions"
    status = "Enabled"

    filter {
      prefix = "transactions/"
    }

    transition {
      days          = 90
      storage_class = "GLACIER_IR"
    }

    expiration {
      days = 2555
    }
  }

  # ルール2: Athenaのクエリ結果一時ファイル（athena-results/）は7日後に自動削除
  rule {
    id     = "cleanup-athena-results"
    status = "Enabled"

    filter {
      prefix = "athena-results/"
    }

    expiration {
      days = 7
    }
  }
}
