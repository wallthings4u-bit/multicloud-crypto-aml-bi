import logging

logger = logging.getLogger(__name__)
import os

import azure.functions as func
import boto3
from azure.identity import ManagedIdentityCredential
from azure.storage.blob import BlobServiceClient

app = func.FunctionApp()

# ==============================================================================
# 環境変数の AWS アクセスキーを用いて AWS S3 クライアントを生成する関数
# ==============================================================================
def get_aws_s3_client():
    region_name = os.environ.get("AWS_DEFAULT_REGION", "ap-northeast-1")
    return boto3.client("s3", region_name=region_name)

# ==============================================================================
# AWS S3 から未取得の Parquet ファイルを検索し Azure Blob へ差分同期する関数
# ==============================================================================
def sync_s3_to_blob():
    s3_bucket = os.environ["AWS_S3_BUCKET_NAME"]
    account_name = os.environ["AZURE_STORAGE_ACCOUNT"]
    container_name = os.environ["AZURE_STORAGE_CONTAINER"]

    s3_client = get_aws_s3_client()
    blob_url = "https://" + account_name + ".blob.core.windows.net"
    blob_service = BlobServiceClient(account_url=blob_url, credential=ManagedIdentityCredential())
    container_client = blob_service.get_container_client(container_name)
    existing_blobs = {b.name for b in container_client.list_blobs()}

    paginator = s3_client.get_paginator("list_objects_v2")
    synced_count = 0

    for page in paginator.paginate(Bucket=s3_bucket, Prefix="transactions/"):
        for obj in page.get("Contents", []):
            key = obj["Key"]
            if not key.endswith(".parquet") or key in existing_blobs:
                continue
            body = s3_client.get_object(Bucket=s3_bucket, Key=key)["Body"].read()
            container_client.upload_blob(name=key, data=body, overwrite=True)
            synced_count += 1

    logger.info(f"Synced {synced_count} new parquet files to Azure Blob.")
    return synced_count

# ==============================================================================
# 5分おきに自動実行して S3 から Azure Blob へ差分同期するタイマートリガー
# ==============================================================================
@app.timer_trigger(schedule="0 */5 * * * *", arg_name="myTimer", run_on_startup=False)
def scheduled_s3_sync(myTimer: func.TimerRequest) -> None:
    logger.info("Scheduled S3 to Blob sync started.")
    sync_s3_to_blob()

# ==============================================================================
# デプロイ後の動作確認や手動同期を即座に実行するための HTTP トリガー
# ==============================================================================
@app.route(route="sync", auth_level=func.AuthLevel.FUNCTION)
def manual_s3_sync(req: func.HttpRequest) -> func.HttpResponse:
    logger.info("Manual HTTP S3 to Blob sync triggered.")
    try:
        count = sync_s3_to_blob()
        return func.HttpResponse(f"Synced {count} new parquet files.", status_code=200)
    except Exception as e:
        logger.exception("Failed to sync S3 to Blob.")
        return func.HttpResponse(f"Error: {e!s}", status_code=500)
