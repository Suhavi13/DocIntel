"""File storage, behind a small interface.

Today files go to a local folder. In production you'd swap in cloud storage
(e.g. S3) by writing another class with the same three methods; nothing else
in the app would need to change.
"""
from pathlib import Path
from typing import Protocol

from app.config import settings


class Storage(Protocol):
    def save(self, key: str, data: bytes) -> None: ...
    def path(self, key: str) -> Path: ...
    def delete(self, key: str) -> None: ...


class LocalStorage:
    def __init__(self, root: str):
        self.root = Path(root).resolve()

    def path(self, key: str) -> Path:
        full = (self.root / key).resolve()
        # Defence in depth: never allow a key to escape the storage folder.
        if not full.is_relative_to(self.root):
            raise ValueError("Invalid storage key")
        return full

    def save(self, key: str, data: bytes) -> None:
        target = self.path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def delete(self, key: str) -> None:
        self.path(key).unlink(missing_ok=True)


storage: Storage = LocalStorage(settings.upload_dir)
