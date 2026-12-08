# ==============================================================================
# Azure リソースグループ（本プロジェクトのAzure側リソースを統合管理）
# ==============================================================================
resource "azurerm_resource_group" "main" {
  name     = "rg-${var.project_name}-prod"
  location = var.location

  tags = {
    Project     = var.project_name
    Environment = "prod"
    ManagedBy   = "Terraform"
  }
}

# ==============================================================================
# ストレージアカウント名の一意性を確保するためのランダム文字列生成
# ==============================================================================
resource "random_string" "storage_suffix" {
  length  = 6
  special = false
  upper   = false
}

# ==============================================================================
# データレイク ＆ Functions ランタイム用ストレージアカウント
# （LRS: ローカル冗長ストレージを採用し、コストを最小化）
# ==============================================================================
resource "azurerm_storage_account" "datalake" {
  name                            = "stmulticloudaml${random_string.storage_suffix.result}"
  resource_group_name             = azurerm_resource_group.main.name
  location                        = azurerm_resource_group.main.location
  account_tier                    = "Standard"
  account_replication_type        = "LRS"
  min_tls_version                 = "TLS1_2"
  allow_nested_items_to_be_public = false

  tags = {
    Project     = var.project_name
    Environment = "prod"
    ManagedBy   = "Terraform"
  }
}

# ==============================================================================
# AWS S3 から同期した Parquet ファイルを格納する Blob コンテナ
# ==============================================================================
resource "azurerm_storage_container" "transactions" {
  name                  = "aml-transactions"
  storage_account_id    = azurerm_storage_account.datalake.id
  container_access_type = "private"
}

