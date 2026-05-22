from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class StoredObject:
    key: str
    uri: str
    content_type: str | None


class StorageAdapter(Protocol):
    def save_bytes(self, key: str, data: bytes, content_type: str | None = None) -> StoredObject: ...

    def read_bytes(self, key: str) -> bytes: ...

    def exists(self, key: str) -> bool: ...

    def url_for(self, key: str) -> str: ...

    def delete(self, key: str) -> None: ...
