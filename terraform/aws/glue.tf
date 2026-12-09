# Athena用のGlueデータカタログデータベース
resource "aws_glue_catalog_database" "aml_db" {
  name        = "crypto_aml_db"
  description = "Crypto AML transaction logs catalog"
}

# S3上のParquet取引データを定義する外部テーブル（Partition Projection対応）
resource "aws_glue_catalog_table" "transactions" {
  name          = "transactions"
  database_name = aws_glue_catalog_database.aml_db.name
  table_type    = "EXTERNAL_TABLE"

  parameters = {
    "classification"            = "parquet"
    "parquet.compression"       = "SNAPPY"
    "projection.enabled"        = "true"
    "projection.year.type"      = "integer"
    "projection.year.range"     = "2024,2030"
    "projection.month.type"     = "integer"
    "projection.month.range"    = "1,12"
    "projection.month.digits"   = "2"
    "projection.day.type"       = "integer"
    "projection.day.range"      = "1,31"
    "projection.day.digits"     = "2"
    "storage.location.template" = "s3://${aws_s3_bucket.aml_datalake.bucket}/transactions/year=$${year}/month=$${month}/day=$${day}/"
  }

  storage_descriptor {
    location      = "s3://${aws_s3_bucket.aml_datalake.bucket}/transactions/"
    input_format  = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat"
    output_format = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetOutputFormat"

    ser_de_info {
      name                  = "ParquetHiveSerDe"
      serialization_library = "org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe"
      parameters = {
        "serialization.format" = "1"
      }
    }

    columns {
      name = "txid"
      type = "string"
    }
    columns {
      name = "total_btc"
      type = "double"
    }
    columns {
      name = "total_jpy"
      type = "double"
    }
    columns {
      name = "btc_jpy_rate"
      type = "double"
    }
    columns {
      name = "fee_sats"
      type = "bigint"
    }
    columns {
      name = "fee_rate_sat_vb"
      type = "double"
    }
    columns {
      name = "vin_count"
      type = "bigint"
    }
    columns {
      name = "vout_count"
      type = "bigint"
    }
    columns {
      name = "aml_score"
      type = "bigint"
    }
    columns {
      name = "severity"
      type = "string"
    }
    columns {
      name = "triggered_rules"
      type = "string"
    }
    columns {
      name = "detected_at_jst"
      type = "string"
    }
  }

  partition_keys {
    name = "year"
    type = "string"
  }
  partition_keys {
    name = "month"
    type = "string"
  }
  partition_keys {
    name = "day"
    type = "string"
  }
}

# Streamlit側で参照するためのGlueデータベース名出力
output "glue_database_name" {
  value = aws_glue_catalog_database.aml_db.name
}
