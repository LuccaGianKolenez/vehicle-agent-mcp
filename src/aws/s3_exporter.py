from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path
from typing import Tuple

from src.settings import get_settings
from src.utils.exporters import ExportError


def _generate_key(local_path: Path, dataset_hash: str) -> str:
    timestamp = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    return f"exports/{dataset_hash}/{timestamp}_{local_path.name}"


def _get_s3_client(region: str | None):
    try:
        import boto3
    except ModuleNotFoundError as exc:  # pragma: no cover - defensive path
        raise ExportError("boto3 não está instalado para upload S3.") from exc

    return boto3.client("s3", region_name=region)


def _presign_download(bucket: str, key: str, region: str | None) -> str:
    client = _get_s3_client(region)
    return client.generate_presigned_url(
        "get_object",
        Params={"Bucket": bucket, "Key": key},
        ExpiresIn=3600,
    )


async def upload_export(
    local_path: Path,
    *,
    dataset_hash: str,
    bucket: str | None = None,
    region: str | None = None,
) -> Tuple[str, str]:
    """
    Envia um arquivo de exportação para S3.

    Retorna (s3_uri, presigned_download_url).
    """

    if not local_path.exists():
        raise ExportError(f"Arquivo local não encontrado para upload: {local_path}")

    settings = get_settings()
    bucket_name = bucket or settings.aws_export_bucket
    if not bucket_name:
        raise ExportError("AWS_EXPORT_BUCKET não configurado para upload S3.")

    region_name = region or settings.aws_region
    key = _generate_key(local_path, dataset_hash)

    client = _get_s3_client(region_name)

    await asyncio.to_thread(client.upload_file, str(local_path), bucket_name, key)

    s3_uri = f"s3://{bucket_name}/{key}"
    download_url = await asyncio.to_thread(
        _presign_download, bucket_name, key, region_name
    )
    return s3_uri, download_url
