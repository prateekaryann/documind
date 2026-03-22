import uuid

import boto3
import structlog

from documind.core.config import settings

logger = structlog.get_logger()


def get_s3_client() -> boto3.client:
    return boto3.client(
        "s3",
        endpoint_url=settings.r2_endpoint_url,
        aws_access_key_id=settings.r2_access_key_id,
        aws_secret_access_key=settings.r2_secret_access_key,
    )


def upload_file(content: bytes, filename: str) -> str:
    storage_key = f"documents/{uuid.uuid4()}/{filename}"
    client = get_s3_client()
    client.put_object(
        Bucket=settings.r2_bucket_name,
        Key=storage_key,
        Body=content,
        ContentType="application/pdf",
    )
    logger.info("File uploaded to R2", storage_key=storage_key)
    return storage_key


def download_file(storage_key: str) -> bytes:
    client = get_s3_client()
    response = client.get_object(
        Bucket=settings.r2_bucket_name,
        Key=storage_key,
    )
    return response["Body"].read()


def delete_file(storage_key: str) -> None:
    client = get_s3_client()
    client.delete_object(
        Bucket=settings.r2_bucket_name,
        Key=storage_key,
    )
    logger.info("File deleted from R2", storage_key=storage_key)
