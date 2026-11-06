"""Document files on disk. Only generated keys become paths, never uploaded filenames."""

import re
import uuid
from pathlib import Path
from typing import BinaryIO

from jobtrack.config import get_settings

CHUNK_BYTES = 1024 * 1024
_KEY = re.compile(r"^[0-9a-f]{32}$")


class FileTooLargeError(Exception):
    pass


class EmptyFileError(Exception):
    pass


def path_for(key: str) -> Path:
    if not _KEY.fullmatch(key):
        raise ValueError("Invalid storage key")
    return get_settings().upload_dir / key


def save(source: BinaryIO) -> str:
    """Copy `source` to storage and return its new key. Leaves nothing behind on failure."""
    settings = get_settings()
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    key = uuid.uuid4().hex
    path = path_for(key)
    size = 0
    try:
        with path.open("xb") as target:
            while chunk := source.read(CHUNK_BYTES):
                size += len(chunk)
                if size > settings.max_upload_bytes:
                    raise FileTooLargeError
                target.write(chunk)
        if size == 0:
            raise EmptyFileError
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return key


def delete(key: str) -> None:
    path_for(key).unlink(missing_ok=True)
