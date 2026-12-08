# ==============================================================================
# 作成された Azure Function App 名（設定更新・コードデプロイ時に使用）
# ==============================================================================
output "function_app_name" {
  description = "作成された Azure Function App の名前"
  value       = azurerm_linux_function_app.sync.name
}

# ==============================================================================
# 作成されたストレージアカウント名（Power BI 接続時に使用）
# ==============================================================================
output "storage_account_name" {
  description = "作成された Azure Storage Account の名前"
  value       = azurerm_storage_account.datalake.name
}

# ==============================================================================
# 作成されたリソースグループ名
# ==============================================================================
output "resource_group_name" {
  description = "作成された Azure リソースグループの名前"
  value       = azurerm_resource_group.main.name
}
