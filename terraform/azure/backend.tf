# ==============================================================================
# Terraform 基本設定 ＆ リモートステート管理（AWS S3 Backend）
# ==============================================================================
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    # Azure リソース構築用プロバイダ
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
    # ストレージアカウント名の一意性確保用ランダム文字列プロバイダ
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }

  # ステートファイルはAWS側の既存S3バケットに集約管理する
  backend "s3" {
    bucket  = "tfstate-aws-serverless-siem-493309513612"
    key     = "envs/prod/multicloud-crypto-aml-bi-azure.tfstate"
    region  = "ap-northeast-1"
    encrypt = true
  }
}

# ==============================================================================
# Azure プロバイダ設定
# ==============================================================================
provider "azurerm" {
  features {}
  subscription_id = var.azure_subscription_id
}
