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
