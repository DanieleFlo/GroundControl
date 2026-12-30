"""Bounded streaming and immutable registered media paths."""

from pathlib import Path
from uuid import uuid4

MAX_BYTES = 256 * 1024 * 1024
_TYPES = {
    "png": ("image/png", b"\x89PNG\r\n\x1a\n"),
    "jpg": ("image/jpeg", b"\xff\xd8\xff"),
    "gif": ("image/gif", b"GIF8"),
    "webp": ("image/webp", b"WEBP"),
    "mp3": ("audio/mpeg", b"ID3"),
    "wav": ("audio/wav", b"WAVE"),
    "ogg": ("audio/ogg", b"OggS"),
    "flac": ("audio/flac", b"fLaC"),
    "m4a": ("audio/mp4", b"ftyp"),
    "mp4": ("video/mp4", b"ftyp"),
    "mov": ("video/quicktime", b"ftyp"),
    "webm": ("video/webm", b"\x1aE\xdf\xa3"),
    "weba": ("audio/webm", b"\x1aE\xdf\xa3"),
}


def _format(name, data):
    ext = Path(name).suffix[1:].lower()
    if ext == "jpeg":
        ext = "jpg"
    if ext not in _TYPES:
        raise ValueError("Unsupported media type")
    mime, magic = _TYPES[ext]
    if ext in ("wav", "webp"):
        valid = data.startswith(b"RIFF") and data[8:12] == magic
    elif ext in ("mp4", "m4a", "mov"):
        valid = data[4:8] == magic
    else:
        valid = data.startswith(magic) or (
            ext == "mp3" and len(data) > 1 and data[0] == 255 and data[1] >= 224
        )
    if not valid:
        raise ValueError("Invalid media signature")
    return ext, mime


def resolve_asset(root, record, path):
    target = root / path
    if path not in record.assets or target.resolve() != target or not target.is_file():
        raise ValueError(f"Unknown or missing attachment: {path}")
    return target, record.assets[path]


def store_upload(root, key, name, stream):
    chunk = stream.read(65536)
    ext, mime = _format(name, chunk)
    folder = root / ".spec" / "todos" / key / "media"
    if folder.resolve() != folder:
        raise ValueError("Invalid media directory")
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{uuid4().hex}.{ext}"
    file = target.open("xb")
    try:
        with file:
            while chunk:
                if file.tell() + len(chunk) > MAX_BYTES:
                    raise ValueError("Media exceeds 256 MiB")
                file.write(chunk)
                chunk = stream.read(65536)
    except Exception:
        target.unlink()
        raise
    return target.relative_to(root).as_posix(), mime
