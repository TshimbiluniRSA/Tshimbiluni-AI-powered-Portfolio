"""Async-safe access to private objects in S3 or an S3-compatible store.

On AWS the standard credential chain is used (the EC2 instance role). For an
S3-compatible store such as Supabase Storage, set S3_ENDPOINT_URL plus
S3_ACCESS_KEY_ID and S3_SECRET_ACCESS_KEY.
"""

import logging
import os
import uuid
from functools import partial
import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from starlette.concurrency import run_in_threadpool


class S3StorageError(Exception):
    pass


logger = logging.getLogger(__name__)


def _log_storage_error(action, exc):
    """Log why a storage call failed, without keys or object contents."""
    if isinstance(exc, ClientError):
        error = exc.response.get("Error", {})
        status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
        logger.warning(
            "CV storage %s failed: %s %s (HTTP %s)",
            action,
            error.get("Code"),
            error.get("Message"),
            status,
        )
    else:
        logger.warning("CV storage %s failed: %s", action, type(exc).__name__)


def _build_client(region):
    """Create the S3 client, pointing at a custom endpoint when one is set."""
    endpoint = os.getenv("S3_ENDPOINT_URL", "").strip()
    if not endpoint:
        return boto3.client("s3", region_name=region)
    return boto3.client(
        "s3",
        region_name=region,
        endpoint_url=endpoint,
        aws_access_key_id=os.getenv("S3_ACCESS_KEY_ID") or None,
        aws_secret_access_key=os.getenv("S3_SECRET_ACCESS_KEY") or None,
        # Supabase Storage and most S3-compatible stores need path-style
        # addressing and SigV4 presigned URLs.
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )


class S3Storage:
    def __init__(self, client=None):
        self.bucket = os.getenv("S3_BUCKET_NAME", "")
        self.region = os.getenv("AWS_REGION", "eu-west-1")
        self.client = client or _build_client(self.region)

    def _configured(self):
        if not self.bucket:
            raise S3StorageError("CV storage is not configured")

    async def exists(self, key):
        self._configured()
        try:
            await run_in_threadpool(
                self.client.head_object, Bucket=self.bucket, Key=key
            )
            return True
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") in (
                "404",
                "NoSuchKey",
                "NotFound",
            ):
                return False
            _log_storage_error("check", exc)
            raise S3StorageError("CV storage is temporarily unavailable") from None
        except BotoCoreError as exc:
            _log_storage_error("check", exc)
            raise S3StorageError("CV storage is temporarily unavailable") from None

    async def presigned_download(self, key, filename, expiry):
        self._configured()
        params = {
            "Bucket": self.bucket,
            "Key": key,
            "ResponseContentType": "application/pdf",
            "ResponseContentDisposition": f'attachment; filename="{filename}"',
        }
        try:
            return await run_in_threadpool(
                partial(
                    self.client.generate_presigned_url,
                    "get_object",
                    Params=params,
                    ExpiresIn=expiry,
                )
            )
        except (BotoCoreError, ClientError) as exc:
            _log_storage_error("presign", exc)
            raise S3StorageError("CV download could not be prepared") from None

    async def upload_pdf(self, data):
        self._configured()
        prefix = os.getenv("S3_UPLOAD_PREFIX", "cv/uploads").strip("/")
        key = f"{prefix}/{uuid.uuid4()}.pdf"
        try:
            await run_in_threadpool(
                self.client.put_object,
                Bucket=self.bucket,
                Key=key,
                Body=data,
                ContentType="application/pdf",
            )
        except (BotoCoreError, ClientError) as exc:
            _log_storage_error("upload", exc)
            raise S3StorageError("CV upload is temporarily unavailable") from None
        return key

    async def download(self, key):
        self._configured()
        try:
            response = await run_in_threadpool(
                self.client.get_object, Bucket=self.bucket, Key=key
            )
            return await run_in_threadpool(response["Body"].read)
        except (BotoCoreError, ClientError) as exc:
            _log_storage_error("download", exc)
            raise S3StorageError("CV file is temporarily unavailable") from None

    async def delete(self, key):
        self._configured()
        public = os.getenv("S3_PUBLIC_CV_KEY", "cv/public/tshimbiluni-nedambale-cv.pdf")
        if key == public:
            raise S3StorageError("The public CV cannot be deleted")
        try:
            await run_in_threadpool(
                self.client.delete_object, Bucket=self.bucket, Key=key
            )
        except (BotoCoreError, ClientError) as exc:
            _log_storage_error("delete", exc)
            raise S3StorageError("Temporary CV cleanup failed") from None
