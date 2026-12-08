# ==============================================================================
# Azure Functions 用 App Service プラン（従量課金 Y1 / ほぼ0円運用）
# ==============================================================================
resource "azurerm_service_plan" "functions" {
  name                = "asp-${var.project_name}-func"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  os_type             = "Linux"
  sku_name            = "Y1"

  tags = {
    Project     = var.project_name
    Environment = "prod"
    ManagedBy   = "Terraform"
  }
}

# ==============================================================================
# AWS S3 同期用 Azure Function App（Python 3.11 / マネージドID有効）
# ==============================================================================
resource "azurerm_linux_function_app" "sync" {
  name                       = "func-${var.project_name}-sync-${random_string.storage_suffix.result}"
  resource_group_name        = azurerm_resource_group.main.name
  location                   = azurerm_resource_group.main.location
  service_plan_id            = azurerm_service_plan.functions.id
  storage_account_name       = azurerm_storage_account.datalake.name
  storage_account_access_key = azurerm_storage_account.datalake.primary_access_key

  # Azure Blob Storage へのキーレス接続用システム割り当てマネージドID
  identity {
    type = "SystemAssigned"
  }

  site_config {
    application_stack {
      python_version = "3.11"
    }
  }

  # Python コードから参照する環境変数（AWS認証キーは CLI から暗号化設定し ignore_changes で保護）
  app_settings = {
    "FUNCTIONS_WORKER_RUNTIME" = "python"
    "AWS_S3_BUCKET_NAME"       = var.aws_s3_bucket_name
    "AWS_DEFAULT_REGION"       = "ap-northeast-1"
    "AZURE_STORAGE_ACCOUNT"    = azurerm_storage_account.datalake.name
    "AZURE_STORAGE_CONTAINER"  = azurerm_storage_container.transactions.name
  }

  lifecycle {
    ignore_changes = [
      app_settings["AWS_ACCESS_KEY_ID"],
      app_settings["AWS_SECRET_ACCESS_KEY"],
      app_settings["WEBSITE_RUN_FROM_PACKAGE"],
    ]
  }

  tags = {
    Project     = var.project_name
    Environment = "prod"
    ManagedBy   = "Terraform"
  }
}

# ==============================================================================
# Functions のマネージドIDに対する Blob Storage 読み書き権限付与（キーレス接続）
# ==============================================================================
resource "azurerm_role_assignment" "func_blob_contributor" {
  scope                = azurerm_storage_account.datalake.id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = azurerm_linux_function_app.sync.identity[0].principal_id
}
