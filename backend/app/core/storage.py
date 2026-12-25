"""Encrypted file storage.

Files are split into 64 KiB chunks and sealed with AES-256-GCM. The chunk number, the storage key name and
a last-chunk marker are authenticated, so chunks cannot be reordered, swapped between files or cut off
without detection. Chunking also allows seeking inside a long recording without decrypting all of it.
"""
from __future__ import annotations

import hashlib
import os
import secrets
import struct
import tempfile
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .config import get_settings

MAGIC = b"ASTROENC1"
PLAIN = 64 * 1024
TAG = 16
HEADER = len(MAGIC) + 8


class StorageError(Exception):
    pass


class TooLarge(StorageError):
    pass


@dataclass(frozen=True)
class Stored:
    key: str
    size: int
    sha256: str


def _path(key: str) -> Path:
    if not key or any(c not in "0123456789abcdef/" for c in key) or ".." in key:
        raise StorageError("invalid storage key")
    return get_settings().storage_dir / key


def _nonce(prefix: bytes, index: int) -> bytes:
    return prefix + struct.pack(">I", index)


def _aad(key: str, index: int, last: bool) -> bytes:
    return f"{key}|{index}|{int(last)}".encode()


def save(chunks: Iterable[bytes], max_bytes: int) -> Stored:
    """Encrypts a stream to disk. Raises TooLarge as soon as the limit is passed, leaving nothing behind."""
    name = secrets.token_hex(20)
    key = f"{name[:2]}/{name}"
    return seal(chunks, _path(key), key, max_bytes)


def seal(chunks: Iterable[bytes], path: Path, name: str, max_bytes: int | None = None) -> Stored:
    """Encrypts a stream into one file. The same name is needed to open it again."""
    path.parent.mkdir(parents=True, exist_ok=True)
    cipher = AESGCM(get_settings().storage_key_bytes)
    prefix = secrets.token_bytes(8)
    digest, size, index, buffer = hashlib.sha256(), 0, 0, bytearray()
    partial = path.with_suffix(".part")
    try:
        with partial.open("wb") as out:
            out.write(MAGIC + prefix)
            for chunk in chunks:
                size += len(chunk)
                if max_bytes is not None and size > max_bytes:
                    raise TooLarge(f"file is larger than {max_bytes // (1024 * 1024)} MB")
                digest.update(chunk)
                buffer += chunk
                while len(buffer) > PLAIN:  # strictly greater: the final chunk must be marked as last
                    out.write(cipher.encrypt(_nonce(prefix, index), bytes(buffer[:PLAIN]), _aad(name, index, False)))
                    del buffer[:PLAIN]
                    index += 1
            out.write(cipher.encrypt(_nonce(prefix, index), bytes(buffer), _aad(name, index, True)))
        partial.replace(path)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise
    return Stored(name, size, digest.hexdigest())


def save_bytes(data: bytes) -> Stored:
    return save([data], len(data) + 1)


def read_range(key: str, size: int, start: int = 0, end: int | None = None) -> Iterator[bytes]:
    """Yields decrypted bytes start..end inclusive."""
    return _unseal(_path(key), key, size, start, end)


def _unseal(path: Path, name: str, size: int, start: int = 0, end: int | None = None) -> Iterator[bytes]:
    end = size - 1 if end is None else min(end, size - 1)
    if not path.is_file():
        raise StorageError("stored file is missing")
    cipher = AESGCM(get_settings().storage_key_bytes)
    last_index = max(0, (size - 1) // PLAIN)
    with path.open("rb") as fh:
        head = fh.read(HEADER)
        if not head.startswith(MAGIC):
            raise StorageError("not an encrypted storage file")
        prefix = head[len(MAGIC):]
        if size == 0:
            return
        for index in range(start // PLAIN, end // PLAIN + 1):
            fh.seek(HEADER + index * (PLAIN + TAG))
            block = fh.read(PLAIN + TAG)
            try:
                plain = cipher.decrypt(_nonce(prefix, index), block, _aad(name, index, index == last_index))
            except InvalidTag as exc:
                raise StorageError("stored file failed its integrity check") from exc
            low = start - index * PLAIN if index == start // PLAIN else 0
            high = end - index * PLAIN + 1 if index == end // PLAIN else PLAIN
            yield plain[low:high]


def read_all(key: str, size: int) -> bytes:
    return b"".join(read_range(key, size))


@contextmanager
def decrypted_file(key: str, size: int, suffix: str = "") -> Iterator[Path]:
    """Decrypts to a private temporary file for tools that need a path; always deleted afterwards."""
    with opened(_path(key), key, size, suffix) as path:
        yield path


@contextmanager
def opened(sealed: Path, sealed_name: str, size: int, suffix: str = "") -> Iterator[Path]:
    """The same for a file that was made with seal()."""
    folder = get_settings().temp_dir
    folder.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(suffix=suffix, dir=folder)
    path = Path(name)
    try:
        with os.fdopen(fd, "wb") as out:
            for block in _unseal(sealed, sealed_name, size):
                out.write(block)
        yield path
    finally:
        path.unlink(missing_ok=True)


def delete(key: str) -> None:
    _path(key).unlink(missing_ok=True)


def iter_file(fh: BinaryIO, block: int = 256 * 1024) -> Iterator[bytes]:
    while data := fh.read(block):
        yield data
