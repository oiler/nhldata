"""Object storage for the site's data sets, behind one small interface (v3.5.0).

pipeline/publish_data.py writes sets with it, and browser/data_refresh.py
reads them. S3Store talks to Fly's object storage (Tigris) through boto3.
FolderStore keeps objects as files under a folder; the tests use it in place
of a bucket.

Keys are '/'-separated, such as `manifest.json` or `sets/<set id>/goalies.db`.
"""

import os
import shutil
from pathlib import Path


class FolderStore:
    def __init__(self, root):
        self.root = Path(root)

    def _path(self, key: str) -> Path:
        return self.root / key

    def get_bytes(self, key: str) -> bytes | None:
        """The object's bytes, or None when it doesn't exist."""
        p = self._path(key)
        return p.read_bytes() if p.is_file() else None

    def download(self, key: str, dest) -> None:
        shutil.copyfile(self._path(key), dest)

    # A folder has no headers, so cache_control and content_type are accepted
    # and dropped.
    def upload(self, path, key: str, cache_control=None, content_type=None) -> None:
        p = self._path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, p)

    def put_bytes(self, key: str, data: bytes, cache_control=None,
                  content_type="application/json") -> None:
        p = self._path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)

    def copy(self, src: str, dst: str) -> None:
        p = self._path(dst)
        p.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self._path(src), p)

    def size(self, key: str) -> int | None:
        p = self._path(key)
        return p.stat().st_size if p.is_file() else None

    def list_keys(self, prefix: str) -> list[str]:
        if not self.root.exists():
            return []
        keys = (p.relative_to(self.root).as_posix() for p in self.root.rglob("*") if p.is_file())
        return sorted(k for k in keys if k.startswith(prefix))

    def delete(self, keys) -> None:
        for k in keys:
            self._path(k).unlink(missing_ok=True)


class S3Store:
    def __init__(self, bucket: str, client=None):
        self.bucket = bucket
        if client is None:
            # Imported here so the app and the tests load boto3 only when a
            # bucket is configured.
            import boto3
            from botocore.config import Config

            client = boto3.client(
                "s3",
                endpoint_url=os.environ.get("AWS_ENDPOINT_URL_S3"),
                region_name=os.environ.get("AWS_REGION", "auto"),
                config=Config(connect_timeout=10, read_timeout=60, retries={"max_attempts": 3}),
            )
        self.client = client

    def _missing(self, err) -> bool:
        code = str(err.response.get("Error", {}).get("Code", ""))
        return code in ("404", "NoSuchKey", "NotFound")

    def get_bytes(self, key: str) -> bytes | None:
        from botocore.exceptions import ClientError

        try:
            return self.client.get_object(Bucket=self.bucket, Key=key)["Body"].read()
        except ClientError as e:
            if self._missing(e):
                return None
            raise

    def download(self, key: str, dest) -> None:
        self.client.download_file(self.bucket, key, str(dest))

    def upload(self, path, key: str, cache_control=None, content_type=None) -> None:
        extra = {}
        if cache_control:
            extra["CacheControl"] = cache_control
        if content_type:
            extra["ContentType"] = content_type
        self.client.upload_file(str(path), self.bucket, key, ExtraArgs=extra or None)

    def put_bytes(self, key: str, data: bytes, cache_control=None,
                  content_type="application/json") -> None:
        extra = {"CacheControl": cache_control} if cache_control else {}
        self.client.put_object(Bucket=self.bucket, Key=key, Body=data,
                               ContentType=content_type, **extra)

    def copy(self, src: str, dst: str) -> None:
        """A server-side copy, which keeps the object's headers."""
        self.client.copy_object(Bucket=self.bucket, Key=dst,
                                CopySource={"Bucket": self.bucket, "Key": src})

    def size(self, key: str) -> int | None:
        from botocore.exceptions import ClientError

        try:
            return self.client.head_object(Bucket=self.bucket, Key=key)["ContentLength"]
        except ClientError as e:
            if self._missing(e):
                return None
            raise

    def list_keys(self, prefix: str) -> list[str]:
        keys = []
        for page in self.client.get_paginator("list_objects_v2").paginate(
                Bucket=self.bucket, Prefix=prefix):
            keys += [o["Key"] for o in page.get("Contents", [])]
        return sorted(keys)

    def delete(self, keys) -> None:
        keys = list(keys)
        for i in range(0, len(keys), 1000):
            self.client.delete_objects(
                Bucket=self.bucket,
                Delete={"Objects": [{"Key": k} for k in keys[i:i + 1000]], "Quiet": True})


def store_from_env(var: str = "BUCKET_NAME") -> S3Store | None:
    """An S3Store for the bucket named in $<var>, or None when it isn't set.

    BUCKET_NAME is the site's private bucket; PLAY_BUCKET_NAME is the public
    play bucket (v3.6.0), which mininet writes with the same key.

    boto3 reads AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY from the
    environment; `fly storage create` sets them with BUCKET_NAME and
    AWS_ENDPOINT_URL_S3.
    """
    bucket = os.environ.get(var)
    return S3Store(bucket) if bucket else None
