#プロバイダとS3バックエンド設定
terraform {
  required_version = ">= 1.5.0"

  backend "s3" {
    bucket  = "tfstate-aws-serverless-siem-493309513612"
    key     = "envs/prod/multicloud-crypto-aml-bi-aws.tfstate"
    region  = "ap-northeast-1"
    encrypt = true
  }

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    archive = {
      source  = "hashicorp/archive"
      version = "~> 2.4"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}

provider "aws" {
  region = "ap-northeast-1"
}

data "aws_caller_identity" "current" {}
