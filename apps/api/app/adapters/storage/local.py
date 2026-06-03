from __future__ import annotations

from pathlib import Path
from urllib.parse import unquote, urlparse

from app.adapters.storage.base import StoredObject


class LocalStorageAdapter:
    def __init__(self, root: Path) -> None:
        self.root = root.expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path_for(self, key: str) -> Path:
        safe = key.lstrip("/").replace("..", "")
        return self.root / safe

    def save_bytes(self, key: str, data: bytes, content_type: str | None = None) -> StoredObject:
        path = self._path_for(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return StoredObject(key=key, uri=f"file://{path}", content_type=content_type)

    def read_bytes(self, key: str) -> bytes:
        return self._path_for(self.key_from_uri(key)).read_bytes()

    def exists(self, key: str) -> bool:
        return self._path_for(self.key_from_uri(key)).is_file()

    def url_for(self, key: str) -> str:
        return f"/api/storage/{key.lstrip('/')}"

    def delete(self, key: str) -> None:
        path = self._path_for(self.key_from_uri(key))
        if path.is_file():
            path.unlink()

    def key_from_uri(self, value: str) -> str:
        if value.startswith("file://"):
            parsed = Path(unquote(urlparse(value).path))
            try:
                return str(parsed.relative_to(self.root))
            except ValueError:
                return str(parsed)
        return value
