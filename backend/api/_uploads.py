"""Shared bounded streaming upload and ZIP-bomb validation utilities for Juno v2."""

from __future__ import annotations

import io
import zipfile

from fastapi import HTTPException, UploadFile

UPLOAD_CHUNK_BYTES = 64 * 1024  # 64 KB streaming chunks
MAX_DEFAULT_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB
MAX_MEDIA_UPLOAD_BYTES = 15 * 1024 * 1024  # 15 MB


async def read_upload_limited(upload: UploadFile, max_bytes: int, label: str) -> bytes:
    """Read an uploaded file in 64 KB chunks and abort immediately with HTTP 413 on overflow."""
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(UPLOAD_CHUNK_BYTES)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            mb = max(1, max_bytes // (1024 * 1024))
            raise HTTPException(
                status_code=413,
                detail=f"{label} exceeds maximum size limit ({mb} MB).",
            )
        chunks.append(chunk)
    return b"".join(chunks)


def validate_zip_bomb(
    raw_bytes: bytes,
    *,
    max_entries: int = 2000,
    max_uncompressed_bytes: int = 100 * 1024 * 1024,
    label: str = "Archive",
) -> None:
    """Validate an OOXML/ZIP payload before parsing to reject zip bombs and encrypted archives."""
    try:
        with zipfile.ZipFile(io.BytesIO(raw_bytes), "r") as zf:
            infos = zf.infolist()
            if len(infos) > max_entries:
                raise ValueError(
                    f"{label} contains too many entries ({len(infos)} > {max_entries})."
                )
            total_uncompressed = 0
            for info in infos:
                if info.flag_bits & 0x1:
                    raise ValueError(f"{label} is encrypted and cannot be imported.")
                if info.file_size < 0:
                    raise ValueError(f"{label} contains an invalid entry size.")
                total_uncompressed += int(info.file_size)
                if total_uncompressed > max_uncompressed_bytes:
                    mb = max(1, max_uncompressed_bytes // (1024 * 1024))
                    raise ValueError(
                        f"{label} uncompressed content exceeds safety limit ({mb} MB)."
                    )
    except zipfile.BadZipFile as exc:
        raise ValueError(f"{label} is not a valid ZIP/OOXML archive.") from exc
