from __future__ import annotations

from urllib.parse import quote

from app.adapters.storage.base import StoredObject


class S3StorageAdapter:
    def __init__(
        self,
        *,
        bucket: str,
        region: str,
        endpoint_url: str | None,
        access_key_id: str,
        secret_access_key: str,
        force_path_style: bool = True,
    ) -> None:
        import boto3
        from botocore.config import Config

        self.bucket = bucket
        self._client = boto3.client(
            "s3",
            region_name=region,
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key_id,
            aws_secret_access_key=secret_access_key,
            config=Config(s3={"addressing_style": "path" if force_path_style else "virtual"}),
        )

    def save_bytes(self, key: str, data: bytes, content_type: str | None = None) -> StoredObject:
        args: dict[str, str] = {}
        if content_type:
            args["ContentType"] = content_type
        self._client.put_object(Bucket=self.bucket, Key=key, Body=data, **args)
        return StoredObject(key=key, uri=f"s3://{self.bucket}/{key}", content_type=content_type)

    def read_bytes(self, key: str) -> bytes:
        parsed_key = self.key_from_uri(key)
        response = self._client.get_object(Bucket=self.bucket, Key=parsed_key)
        return response["Body"].read()

    def exists(self, key: str) -> bool:
        parsed_key = self.key_from_uri(key)
        try:
            self._client.head_object(Bucket=self.bucket, Key=parsed_key)
            return True
        except Exception:
            return False

    def url_for(self, key: str) -> str:
        return f"/api/storage/{quote(self.key_from_uri(key))}"

    def delete(self, key: str) -> None:
        self._client.delete_object(Bucket=self.bucket, Key=self.key_from_uri(key))

    def key_from_uri(self, value: str) -> str:
        prefix = f"s3://{self.bucket}/"
        return value.removeprefix(prefix).lstrip("/")
